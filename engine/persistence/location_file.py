"""
Sentinel Location File

Opens MaxMind's GeoLite2 City file, which turns an IP address into a place. The file is optional and not in
the repo: assets/README.md says how to add it.
"""

import logging
from functools import lru_cache
from typing import Optional

import geoip2.database


logger = logging.getLogger(__name__)

LOCATION_FILE = "assets/GeoLite2-City.mmdb"


def open_location_file() -> Optional[geoip2.database.Reader]:
    """A reader of the location file, or None without it."""
    try:
        return geoip2.database.Reader(LOCATION_FILE)
    except FileNotFoundError:
        _warn_once("is missing")
    except Exception as e:
        _warn_once(f"can't be read ({e})")
    return None


@lru_cache(maxsize=None)
def _warn_once(problem: str) -> None:
    """Two parts of the engine open the file; one line in the log is enough."""
    logger.warning(
        f"{LOCATION_FILE} {problem}: the engine runs without it, and every location is unknown. "
        f"assets/README.md says how to add it."
    )
