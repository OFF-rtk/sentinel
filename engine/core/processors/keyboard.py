"""
Sentinel Keyboard Processor

Stateful feature engineering for keyboard biometrics.
Extracts dwell time, flight time, and error rate from raw key events.
Implements a sliding window with configurable stride for continuous streaming.
"""

import math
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

# Debug flag
DEBUG = True


# =============================================================================
# Internal Data Structures
# =============================================================================

@dataclass
class KeyPress:
    """Paired key press with down and up timestamps."""
    press_time: float  # DOWN timestamp
    release_time: float  # UP timestamp
    
    @property
    def dwell_time(self) -> float:
        """Time key was held down (ms)."""
        return self.release_time - self.press_time


@dataclass
class KeyDown:
    """A key that went down and is not up yet."""
    key: str
    press_time: float
    keystroke: int  # its number in the session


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
    
    def __init__(self, state: Optional[Dict[str, Any]] = None) -> None:
        """Start empty, or go on from the `state()` of an earlier processor."""
        state = state or {}
        self._keystroke_count: int = state.get("keystroke_count", 0)
        self._downs: List[KeyDown] = [KeyDown(*d) for d in state.get("downs", [])]
        self._key_presses: List[KeyPress] = [KeyPress(*p) for p in state.get("presses", [])]
        # Per event: is it an error key going down (True), another key going down (False), or a key going up (None)?
        self._recent_events: List[Optional[bool]] = list(state.get("recent_events", []))
    
    def state(self) -> Dict[str, Any]:
        """What the next batch needs, ready for JSON. Its size is limited, and only keys still held down are named."""
        return {
            "keystroke_count": self._keystroke_count,
            "downs": [[d.key, d.press_time, d.keystroke] for d in self._downs],
            "presses": [[p.press_time, p.release_time] for p in self._key_presses],
            "recent_events": self._recent_events,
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
            down = KeyDown(event.key, event.timestamp, self._keystroke_count)
            went_down_last = bool(self._recent_events) and self._recent_events[-1] is not None
            if went_down_last and self._downs and self._downs[-1].key == event.key:
                # The same key twice, with nothing between: it is held and repeats itself, so its first DOWN counts
                down.press_time = self._downs[-1].press_time
            # A DOWN that still waits for this key lost its UP. So did one that waits for a whole window
            self._downs = [d for d in self._downs
                           if d.key != event.key and self._keystroke_count - d.keystroke < WINDOW_SIZE] + [down]
            self._recent_events.append(event.key in self.ERROR_KEYS)
            
            if DEBUG:
                print(f"[PROCESSOR] Keystroke #{self._keystroke_count}: {event.key} DOWN")
            
        elif event.event_type == KeyEventType.UP:
            held = next((d for d in self._downs if d.key == event.key), None)
            if held is not None:
                self._downs.remove(held)
                kp = KeyPress(press_time=held.press_time, release_time=event.timestamp)
                self._key_presses = (self._key_presses + [kp])[-KEPT_PRESSES:]
                
                if DEBUG:
                    print(f"[PROCESSOR] Paired {event.key}: dwell={kp.dwell_time:.1f}ms")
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
            if DEBUG:
                window_num = 1 + (self._keystroke_count - WINDOW_SIZE) // WINDOW_STRIDE
                print(f"[PROCESSOR] 📊 Emitting window #{window_num} at keystroke {self._keystroke_count}")
            
            return self._extract_features_from_window()
        
        return None
    
    def _extract_features_from_window(self) -> Dict[str, float]:
        """Extract features from the last WINDOW_SIZE keypresses."""
        # Sort keypresses by time
        sorted_presses = sorted(self._key_presses, key=lambda kp: kp.press_time)
        
        # Take the last WINDOW_SIZE keypresses
        window_presses = sorted_presses[-WINDOW_SIZE:]
        
        if len(window_presses) < 2:
            return self._empty_features()
        
        # Extract dwell times
        dwell_times = [kp.dwell_time for kp in window_presses if kp.dwell_time >= 0]
        
        # Extract flight times
        flight_times = self._extract_flight_times(window_presses)
        
        # Calculate error rate from recent events
        error_rate = self._calculate_error_rate()
        
        features = {
            "dwell_time_mean": self._mean(dwell_times),
            "dwell_time_std": self._std(dwell_times),
            "flight_time_mean": self._mean(flight_times),
            "flight_time_std": self._std(flight_times),
            "error_rate": error_rate,
        }
        
        if DEBUG:
            print("[PROCESSOR] Features extracted:")
            for k, v in features.items():
                print(f"[PROCESSOR]   {k}: {v:.4f}")
        
        return features
    
    # extract_features removed (legacy batch API)
    # _pair_events removed (legacy helper)
    
    def _extract_flight_times(self, key_presses: List[KeyPress]) -> List[float]:
        """
        Calculate flight times between consecutive key presses.
        Applies the "coffee break" rule to filter pauses.
        """
        flight_times: List[float] = []
        filtered_count = 0
        
        for i in range(len(key_presses) - 1):
            current = key_presses[i]
            next_press = key_presses[i + 1]
            
            # Flight = Next key DOWN - Current key UP
            flight = next_press.press_time - current.release_time
            
            # Coffee break rule: skip long pauses
            if flight <= MAX_FLIGHT_TIME_MS:
                flight_times.append(flight)
            else:
                filtered_count += 1
        
        if DEBUG and filtered_count > 0:
            print(f"[PROCESSOR] _extract_flight_times: Filtered out {filtered_count} pauses > {MAX_FLIGHT_TIME_MS}ms")
        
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
    
    def _empty_features(self) -> Dict[str, float]:
        """Return empty feature set when no valid data."""
        return {
            "dwell_time_mean": 0.0,
            "dwell_time_std": 0.0,
            "flight_time_mean": 0.0,
            "flight_time_std": 0.0,
            "error_rate": 0.0,
        }
    
    def reset(self) -> None:
        """Reset processor state for a new session."""
        self.__init__()  # type: ignore[misc]
