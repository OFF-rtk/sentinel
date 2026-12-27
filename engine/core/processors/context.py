"""
Sentinel Navigator Context Processor

Enriches raw requests into numeric risk metrics only.
No decisions. No blocking. Pure metric derivation.

Uses GeoIP2 for location lookup and behavioral analysis.
"""

import logging
import math
import time
from typing import Any, Dict, Optional, Tuple

from user_agents import parse as parse_user_agent

from core.schemas.inputs import EvaluationRequest
from persistence.location_file import open_location_file
from persistence.repository import Place, SentinelStateRepository


logger = logging.getLogger(__name__)

# The place of an address is often wrong by tens of miles, and phones change address all the time
SAME_AREA_MILES = 100.0


# =============================================================================
# Context Processor
# =============================================================================

class NavigatorContextProcessor:
    """
    Enriches raw requests into numeric risk metrics.
    
    This processor is responsible for:
    1. GeoIP lookup and velocity calculation
    2. Policy violation detection
    3. Unknown user agents
    
    All outputs are numeric metrics - no decisions are made here.
    """
    
    def __init__(self) -> None:
        """Initialize processor with repository and GeoIP reader."""
        self.repo = SentinelStateRepository()
        
        # GeoIP - None without the location file: every place is then unknown
        self.geoip = open_location_file()
    
    def process(self, request: EvaluationRequest) -> Dict[str, Any]:
        """
        Process evaluation request and derive all context metrics.
        
        Args:
            request: The incoming evaluation request with user/network context
            
        Returns:
            Dictionary of metric names to values:
            - geo_velocity_mph: Travel speed since this device was last seen
            - policy_violation: 1.0 if role violates resource access
            - is_unknown_user_agent: 1.0 if it is no known browser
            - current_geo_data: Raw geo dict {city, country, coords}
            Whether the device is known is up to the orchestrator: a proof in the session counts too.
        """
        place = self._resolve_ip(request.network_context.ip_address)
        fingerprint = request.network_context.client_fingerprint
        device_id = fingerprint.device_id if fingerprint else None
        last = self.repo.get_last_place(request.user_session.user_id, device_id) if device_id else None
        
        return {
            "geo_velocity_mph": self._calc_geo_velocity(last, place["coords"], time.time()),
            "last_place_proven": bool(last and last.proven),
            "policy_violation": self._calc_policy_violation(
                request.user_session.role,
                request.business_context.resource_target
            ),
            "is_unknown_user_agent": self._calc_is_unknown_user_agent(
                request.network_context.user_agent
            ),
            "current_geo_data": place,
        }
    
    def _resolve_ip(self, ip_address: str) -> Dict[str, Any]:
        """
        Resolve IP address to location data.
        
        Args:
            ip_address: IPv4 or IPv6 address
            
        Returns:
            Dict with coords, city, country
            Returns neutral defaults for private IPs or on GeoIP failure
        """
        # Check for private/reserved IP ranges
        if self._is_private_ip(ip_address):
            return {
                "coords": None,
                "city": "Unknown",
                "country": "XX",
            }
        
        # If GeoIP is unavailable, return defaults
        if self.geoip is None:
            return {
                "coords": None,
                "city": "Unknown",
                "country": "XX",
            }
        
        try:
            response = self.geoip.city(ip_address)
            
            coords = None
            if response.location.latitude and response.location.longitude:
                coords = (response.location.latitude, response.location.longitude)
            
            return {
                "coords": coords,
                "city": response.city.name or "Unknown",
                "country": response.country.iso_code or "XX",
            }
        except Exception as e:
            logger.debug(f"GeoIP lookup failed for {ip_address}: {e}")
            return {
                "coords": None,
                "city": "Unknown",
                "country": "XX",
            }
    
    def _is_private_ip(self, ip_address: str) -> bool:
        """Check if IP is a private/reserved address."""
        # Simple check for common private ranges
        private_prefixes = (
            "10.",
            "172.16.", "172.17.", "172.18.", "172.19.",
            "172.20.", "172.21.", "172.22.", "172.23.",
            "172.24.", "172.25.", "172.26.", "172.27.",
            "172.28.", "172.29.", "172.30.", "172.31.",
            "192.168.",
            "127.",
            "0.",
            "::1",
            "fe80:",
        )
        return ip_address.startswith(private_prefixes)
    
    def _haversine(
        self,
        lat1: float,
        lon1: float,
        lat2: float,
        lon2: float
    ) -> float:
        """
        Calculate great-circle distance between two points.
        
        Args:
            lat1, lon1: First point coordinates
            lat2, lon2: Second point coordinates
            
        Returns:
            Distance in miles
        """
        # Convert to radians
        lat1_r = math.radians(lat1)
        lon1_r = math.radians(lon1)
        lat2_r = math.radians(lat2)
        lon2_r = math.radians(lon2)
        
        dlat = lat2_r - lat1_r
        dlon = lon2_r - lon1_r
        
        a = (
            math.sin(dlat / 2) ** 2 +
            math.cos(lat1_r) * math.cos(lat2_r) * math.sin(dlon / 2) ** 2
        )
        c = 2 * math.asin(math.sqrt(a))
        
        # Earth's radius in miles
        r = 3956
        
        return r * c
    
    def _calc_geo_velocity(
        self,
        last: Optional[Place],
        coords: Optional[Tuple[float, float]],
        now: float
    ) -> float:
        """Miles per hour since the device was last seen. 0.0 without two places, or when they are too close to say."""
        if last is None or coords is None:
            return 0.0
        miles = self._haversine(*last.coords, *coords)
        if miles < SAME_AREA_MILES:
            return 0.0
        return miles / (max(now - last.seen_at, 1.0) / 3600.0)
    
    def _calc_policy_violation(
        self,
        role: str,
        resource_target: str
    ) -> float:
        """
        Check for role ↔ resource policy violations.
        
        Returns 1.0 if violation detected, 0.0 otherwise.
        """
        role_lower = role.lower()
        resource_lower = resource_target.lower()
        
        # Interns cannot access production resources
        if role_lower == "intern" and "prod" in resource_lower:
            return 1.0
        
        # Viewers cannot access admin resources
        if role_lower == "viewer" and "admin" in resource_lower:
            return 1.0
        
        # Analyst cannot access secrets
        if role_lower == "analyst" and "secret" in resource_lower:
            return 1.0
        
        return 0.0

    def _calc_is_unknown_user_agent(self, user_agent: str) -> float:
        """
        Detect non-browser user agents (bots, scripts, automation tools).
        
        Returns 1.0 if the UA doesn't parse to a known browser family.
        Bot UAs like 'BotAttackDemo/1.0' or 'python-requests' return
        browser.family='Other' from the ua parser.
        """
        ua = parse_user_agent(user_agent)
        
        # ua-parser marks bots and unknown UAs
        if ua.is_bot:
            return 1.0
        
        # 'Other' family means the parser couldn't identify a real browser
        if ua.browser.family == "Other":
            return 1.0
        
        return 0.0
