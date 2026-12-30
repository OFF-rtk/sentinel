"""
Sentinel Keyboard Processor

Stateful feature engineering for keyboard biometrics.
Extracts dwell time, flight time, and error rate from raw key events.
Implements a sliding window with configurable stride for continuous streaming.
"""

import hashlib
import json
import math
import secrets
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from core.schemas.inputs import KeyboardEvent, KeyEventType


# =============================================================================
# Constants
# =============================================================================

# Maximum flight time before considered a "pause" (coffee break rule)
MAX_FLIGHT_TIME_MS = 2000.0

# Window size for feature calculation
WINDOW_SIZE = 50

# Stride for sliding window (every N keystrokes, emit a new feature vector)
WINDOW_STRIDE = 5

# Events the error rate looks at: about WINDOW_SIZE keystrokes, each a DOWN and an UP
ERROR_RATE_EVENTS = WINDOW_SIZE * 2

# Complete key presses to keep. More than a window, because keys can go up in another order than they went down
KEPT_PRESSES = WINDOW_SIZE + 10

# Of the last WINDOW_SIZE keystrokes, so many must be complete key presses (PRIV-23). Some never are: the last key is still
# down, and a key up can get lost. In our recording of a person, 44 to 49 are complete.
MIN_COMPLETE_PRESSES = 40

# Makes the marks of held keys, see KeyDown. New with every start of the engine and never stored
MARK_SECRET = secrets.token_bytes(32)


# =============================================================================
# Internal Data Structures
# =============================================================================

@dataclass
class KeyPress:
    """Paired key press with down and up timestamps."""
    press_time: float  # DOWN timestamp
    release_time: float  # UP timestamp
    keystroke: int = 0  # number of its latest DOWN in the session
    
    @property
    def dwell_time(self) -> float:
        """Time key was held down (ms)."""
        return self.release_time - self.press_time


@dataclass
class KeyDown:
    """
    A key that went down and is not up yet.
    
    Its key up may come in a later batch, and must find it again. The key itself may not be stored (FR-016), so what is
    stored is a mark made with this running engine's secret, see `mark_of`. Whoever reads Redis and can also send events
    into this same session can still find the key, by trying key ups. So a session
    takes events only with the app key and for its own user (D-064).
    """
    mark: str
    press_time: float
    keystroke: int  # number of its latest DOWN in the session
    key: Optional[str] = None  # known only while its own batch is worked on


def mark_of(session_id: str, keystroke: int, key: str) -> str:
    """
    A held key's mark. The same key gets another one at every keystroke, so a text's marks don't show which letters are
    the same, and in every session, so nobody can collect the marks of all letters in a session of their own.
    """
    message = json.dumps([session_id, keystroke, key]).encode()
    return hashlib.blake2b(message, key=MARK_SECRET, digest_size=8).hexdigest()


# =============================================================================
# Keyboard Processor
# =============================================================================

class KeyboardProcessor:
    """
    Processes raw keyboard events to extract behavioral features.
    
    Implements a sliding window with stride for continuous streaming:
    - Window 1: keystrokes 0-49
    - Window 2: keystrokes 5-54  (stride=5)
    - Window 3: keystrokes 10-59
    - etc.
    
    Features extracted:
    - dwell_time_mean: Average time keys are held down (ms)
    - dwell_time_std: Standard deviation of dwell times
    - flight_time_mean: Average time between key releases and next key press (ms)
    - flight_time_std: Standard deviation of flight times
    - error_rate: Ratio of backspace/delete presses to total keypresses
    
    Between two batches, `state()` holds what the next window needs. A processor made from it goes on as if both batches
    were one, so the windows don't depend on how the typing was cut into batches (P-037).
    """
    
    # Keys that indicate typing errors
    ERROR_KEYS = {"Backspace", "Delete", "backspace", "delete"}
    
    def __init__(self, state: Optional[Dict[str, Any]] = None, session_id: str = "") -> None:
        """Start empty, or go on from the `state()` of an earlier processor of the same session."""
        self._session_id = session_id
        state = state or {}
        self._keystroke_count: int = state.get("keystroke_count", 0)
        self._downs: List[KeyDown] = [KeyDown(*d) for d in state.get("downs", [])]
        self._key_presses: List[KeyPress] = [KeyPress(*p) for p in state.get("presses", [])]
        # Per event: is it an error key going down (True), another key going down (False), or a key going up (None)?
        self._recent_events: List[Optional[bool]] = list(state.get("recent_events", []))
        self._repeats: List[int] = list(state.get("repeats", []))  # numbers of the keystrokes a held key made by itself
        # The last WINDOW_SIZE keystrokes can't be judged, and no held key is the reason: many key ups never came (P-041)
        self.unreadable: bool = state.get("unreadable", False)
    
    def state(self) -> Dict[str, Any]:
        """What the next batch needs, ready for JSON. Its size is limited, and it doesn't say which keys were typed."""
        return {
            "keystroke_count": self._keystroke_count,
            "downs": [[d.mark, d.press_time, d.keystroke] for d in self._downs],
            "presses": [[p.press_time, p.release_time, p.keystroke] for p in self._key_presses],
            "recent_events": self._recent_events,
            "repeats": self._repeats,
            "unreadable": self.unreadable,
        }
    
    def process_event(self, event: KeyboardEvent) -> Optional[Dict[str, float]]:
        """
        Process a single keyboard event and return features if window is ready.
        
        This is the main streaming API. Call this for every keyup/keydown event.
        Returns a feature dict every WINDOW_STRIDE keystrokes after reaching
        WINDOW_SIZE keystrokes.
        
        Args:
            event: Single KeyboardEvent (DOWN or UP)
            
        Returns:
            Feature dictionary if window is ready, None otherwise
        """
        # Pair DOWN/UP events
        if event.event_type == KeyEventType.DOWN:
            self._keystroke_count += 1
            # A held key repeats its DOWN but goes up once, so its first DOWN counts
            waiting = next((d for d in self._downs if self._is_key(d, event.key)), None)
            press_time = waiting.press_time if waiting else event.timestamp
            if waiting and waiting.keystroke == self._keystroke_count - 1:
                self._repeats.append(self._keystroke_count)
            self._repeats = [n for n in self._repeats if n > self._keystroke_count - WINDOW_SIZE]
            # A key that has waited for a whole window lost its UP: forget it
            self._downs = [d for d in self._downs
                           if d is not waiting and self._keystroke_count - d.keystroke < WINDOW_SIZE]
            mark = mark_of(self._session_id, self._keystroke_count, event.key)
            self._downs.append(KeyDown(mark, press_time, self._keystroke_count, event.key))
            self._recent_events.append(event.key in self.ERROR_KEYS)
            
        elif event.event_type == KeyEventType.UP:
            held = next((d for d in self._downs if self._is_key(d, event.key)), None)
            if held is not None:
                self._downs.remove(held)
                kp = KeyPress(held.press_time, event.timestamp, held.keystroke)
                self._key_presses = (self._key_presses + [kp])[-KEPT_PRESSES:]
            self._recent_events.append(None)
        
        self._recent_events = self._recent_events[-ERROR_RATE_EVENTS:]
        
        # Check if we should emit a feature vector
        # Need at least WINDOW_SIZE keystrokes
        if self._keystroke_count < WINDOW_SIZE:
            return None
        
        # Emit on first window, then every STRIDE keystrokes
        should_emit = (
            self._keystroke_count == WINDOW_SIZE or
            (self._keystroke_count - WINDOW_SIZE) % WINDOW_STRIDE == 0
        )
        
        if should_emit and event.event_type == KeyEventType.DOWN:
            complete = self._complete_presses()
            self.unreadable = complete + len(self._repeats) < MIN_COMPLETE_PRESSES
            if complete >= MIN_COMPLETE_PRESSES:
                return self._extract_features_from_window()
        
        return None
    
    def _is_key(self, down: KeyDown, key: str) -> bool:
        if down.key is not None:
            return down.key == key
        return down.mark == mark_of(self._session_id, down.keystroke, key)
    
    def _complete_presses(self) -> int:
        """How many of the last WINDOW_SIZE keystrokes are really typing, not only keys that went down?"""
        oldest = self._keystroke_count - WINDOW_SIZE
        return sum(p.keystroke > oldest and p.dwell_time >= 0 for p in self._key_presses)
    
    def _extract_features_from_window(self) -> Dict[str, float]:
        """Extract features from the last WINDOW_SIZE keypresses."""
        # Sort keypresses by time
        sorted_presses = sorted(self._key_presses, key=lambda kp: kp.press_time)
        
        # Take the last WINDOW_SIZE keypresses
        window_presses = sorted_presses[-WINDOW_SIZE:]
        
        # Extract dwell times
        dwell_times = [kp.dwell_time for kp in window_presses if kp.dwell_time >= 0]
        
        # Extract flight times
        flight_times = self._extract_flight_times(window_presses)
        
        # Calculate error rate from recent events
        error_rate = self._calculate_error_rate()
        
        return {
            "dwell_time_mean": self._mean(dwell_times),
            "dwell_time_std": self._std(dwell_times),
            "flight_time_mean": self._mean(flight_times),
            "flight_time_std": self._std(flight_times),
            "error_rate": error_rate,
        }
    
    # extract_features removed (legacy batch API)
    # _pair_events removed (legacy helper)
    
    def _extract_flight_times(self, key_presses: List[KeyPress]) -> List[float]:
        """
        Calculate flight times between consecutive key presses.
        Applies the "coffee break" rule to filter pauses.
        """
        flight_times: List[float] = []
        
        for i in range(len(key_presses) - 1):
            current = key_presses[i]
            next_press = key_presses[i + 1]
            
            # Flight = Next key DOWN - Current key UP
            flight = next_press.press_time - current.release_time
            
            # Coffee break rule: skip long pauses
            if flight <= MAX_FLIGHT_TIME_MS:
                flight_times.append(flight)
        
        return flight_times
    
    def _calculate_error_rate(self) -> float:
        """Calculate ratio of error correction keys to total keypresses."""
        downs = [is_error for is_error in self._recent_events if is_error is not None]
        return sum(downs) / len(downs) if downs else 0.0
    
    def _mean(self, values: List[float]) -> float:
        """Calculate mean of values."""
        if not values:
            return 0.0
        return sum(values) / len(values)
    
    def _std(self, values: List[float]) -> float:
        """Calculate standard deviation of values."""
        if len(values) < 2:
            return 0.0
        
        mean = self._mean(values)
        variance = sum((x - mean) ** 2 for x in values) / len(values)
        return math.sqrt(variance)
    
    def reset(self) -> None:
        """Reset processor state for a new session."""
        self.__init__(session_id=self._session_id)  # type: ignore[misc]
