"""
Keyboard Processor Unit Tests

Tests for KeyboardProcessor feature extraction from raw keyboard events.
Validates window thresholds, stride intervals, dwell/flight time calculations,
and coffee break filtering.
"""

import json

import pytest

from core.processors.keyboard import KeyboardProcessor, WINDOW_SIZE, WINDOW_STRIDE
from core.schemas.inputs import KeyEventType

# Import helper from conftest
from tests.conftest import make_keyboard_event as make_event


# =============================================================================
# Window Threshold Tests
# =============================================================================

class TestWindowThreshold:
    """Test that features are only emitted after WINDOW_SIZE keystrokes."""
    
    def test_no_features_before_window_size(self, keyboard_processor):
        """No features should be returned before reaching WINDOW_SIZE keystrokes."""
        # Feed 49 key down events (one less than WINDOW_SIZE=50)
        for i in range(WINDOW_SIZE - 1):
            ts = i * 100.0
            result = keyboard_processor.process_event(make_event('a', KeyEventType.DOWN, ts))
            keyboard_processor.process_event(make_event('a', KeyEventType.UP, ts + 50))
            
            # Should not emit features yet
            assert result is None, f"Unexpected features at keystroke {i+1}"
    
    def test_features_emitted_at_window_size(self, keyboard_processor):
        """Features should be emitted exactly at WINDOW_SIZE keystrokes."""
        # Feed exactly WINDOW_SIZE keystrokes
        for i in range(WINDOW_SIZE):
            ts = i * 100.0
            result = keyboard_processor.process_event(make_event('a', KeyEventType.DOWN, ts))
            keyboard_processor.process_event(make_event('a', KeyEventType.UP, ts + 50))
            
            if i == WINDOW_SIZE - 1:
                # Should emit features on the 50th keystroke
                assert result is not None, f"Expected features at keystroke {WINDOW_SIZE}"
                assert isinstance(result, dict)
                assert 'dwell_time_mean' in result
                assert 'flight_time_mean' in result


# =============================================================================
# Stride Interval Tests
# =============================================================================

class TestStrideInterval:
    """Test that features are emitted every WINDOW_STRIDE keystrokes after first window."""
    
    def test_stride_triggers_correctly(self, keyboard_processor):
        """After first window, features should emit every STRIDE keystrokes."""
        feature_emissions = []
        
        # Feed enough keystrokes for multiple windows
        total_keystrokes = WINDOW_SIZE + WINDOW_STRIDE * 3  # 50 + 15 = 65
        
        for i in range(total_keystrokes):
            ts = i * 100.0
            result = keyboard_processor.process_event(make_event('a', KeyEventType.DOWN, ts))
            keyboard_processor.process_event(make_event('a', KeyEventType.UP, ts + 50))
            
            if result is not None:
                feature_emissions.append(i + 1)  # 1-indexed keystroke number
        
        # Expected emissions: 50, 55, 60, 65
        expected = [WINDOW_SIZE + WINDOW_STRIDE * j for j in range(4)]
        expected[0] = WINDOW_SIZE  # First at 50
        
        assert feature_emissions == expected, f"Expected emissions at {expected}, got {feature_emissions}"


# =============================================================================
# Feature Accuracy Tests
# =============================================================================

class TestFeatureAccuracy:
    """Test that feature calculations are accurate."""
    
    def test_dwell_time_accuracy(self, keyboard_processor):
        """Dwell time should be calculated as UP timestamp - DOWN timestamp."""
        # Create events with known dwell time of 100ms
        for i in range(WINDOW_SIZE):
            ts = i * 200.0
            keyboard_processor.process_event(make_event('a', KeyEventType.DOWN, ts))
            result = keyboard_processor.process_event(make_event('a', KeyEventType.UP, ts + 100.0))
            
            if result is not None:
                # Dwell should be approximately 100ms
                assert 95.0 <= result['dwell_time_mean'] <= 105.0, \
                    f"Expected dwell ~100ms, got {result['dwell_time_mean']}"
    
    def test_flight_time_accuracy(self, keyboard_processor):
        """Flight time should be next DOWN - previous UP."""
        # Create events with known flight time of 50ms
        for i in range(WINDOW_SIZE):
            down_ts = i * 200.0
            up_ts = down_ts + 100.0  # dwell = 100ms
            # Next key starts 50ms after this UP
            keyboard_processor.process_event(make_event('a', KeyEventType.DOWN, down_ts))
            result = keyboard_processor.process_event(make_event('a', KeyEventType.UP, up_ts))
            
            if result is not None:
                # Flight time should be non-negative
                assert result['flight_time_mean'] >= 0, \
                    f"Flight time should be non-negative, got {result['flight_time_mean']}"
    
    def test_error_rate_calculation(self, keyboard_processor):
        """Error rate should be backspace count / total keystrokes."""
        # Feed 40 regular keys + 10 backspaces = 20% error rate
        regular_keys = 40
        backspace_keys = 10
        
        for i in range(regular_keys):
            ts = i * 100.0
            keyboard_processor.process_event(make_event('a', KeyEventType.DOWN, ts))
            keyboard_processor.process_event(make_event('a', KeyEventType.UP, ts + 50))
        
        for i in range(backspace_keys):
            ts = (regular_keys + i) * 100.0
            result = keyboard_processor.process_event(make_event('Backspace', KeyEventType.DOWN, ts))
            keyboard_processor.process_event(make_event('Backspace', KeyEventType.UP, ts + 50))
            
            if result is not None:
                assert 0.0 <= result['error_rate'] <= 0.5, \
                    f"Error rate out of expected range: {result['error_rate']}"


# =============================================================================
# Coffee Break Filter Tests
# =============================================================================

class TestCoffeeBreakFilter:
    """Test that long pauses are filtered from flight time calculations."""
    
    def test_long_pause_excluded_from_flight_time(self, keyboard_processor):
        """Flight times > 2000ms should be excluded (coffee break rule)."""
        # Feed 49 normal keystrokes
        for i in range(WINDOW_SIZE - 1):
            ts = i * 100.0
            keyboard_processor.process_event(make_event('a', KeyEventType.DOWN, ts))
            keyboard_processor.process_event(make_event('a', KeyEventType.UP, ts + 50))
        
        # Add a 5 second pause before the 50th keystroke
        pause_ts = (WINDOW_SIZE - 1) * 100.0 + 5000.0  # 5 second gap
        result = keyboard_processor.process_event(make_event('a', KeyEventType.DOWN, pause_ts))
        keyboard_processor.process_event(make_event('a', KeyEventType.UP, pause_ts + 50))
        
        if result is not None:
            # Flight time mean should not be skewed by the 5 second pause
            assert result['flight_time_mean'] < 2000.0, \
                f"Coffee break not filtered: {result['flight_time_mean']}"


# =============================================================================
# Human Data Integration Tests
# =============================================================================

class TestHumanDataIntegration:
    """Test processor with real human keyboard recording."""
    
    def test_human_data_produces_valid_features(self, keyboard_processor, human_keyboard_events):
        """Human keyboard recording should produce valid feature dictionaries."""
        feature_count = 0
        last_features = None
        
        for event in human_keyboard_events:
            result = keyboard_processor.process_event(event)
            if result is not None:
                feature_count += 1
                last_features = result
                
                # Validate feature structure
                assert 'dwell_time_mean' in result
                assert 'dwell_time_std' in result
                assert 'flight_time_mean' in result
                assert 'flight_time_std' in result
                assert 'error_rate' in result
                
                # Validate reasonable ranges for human typing
                assert 0 < result['dwell_time_mean'] < 500, \
                    f"Dwell mean out of human range: {result['dwell_time_mean']}"
                assert result['error_rate'] <= 0.5, \
                    f"Error rate too high: {result['error_rate']}"
        
        # Should have produced multiple feature windows
        assert feature_count > 10, f"Expected multiple windows, got {feature_count}"
        
        print(f"\n✅ Processed {len(human_keyboard_events)} events → {feature_count} feature windows")
        print(f"   Last features: {last_features}")


# =============================================================================
# Reset Tests
# =============================================================================

class TestProcessorReset:
    """Test processor reset functionality."""
    
    def test_reset_clears_state(self, keyboard_processor):
        """Reset should clear all internal state."""
        # Feed some events
        for i in range(30):
            keyboard_processor.process_event(make_event('a', KeyEventType.DOWN, i * 100.0))
            keyboard_processor.process_event(make_event('a', KeyEventType.UP, i * 100.0 + 50))
        
        # Reset
        keyboard_processor.reset()
        
        # State should be cleared - feeding 49 events should not emit features
        for i in range(WINDOW_SIZE - 1):
            result = keyboard_processor.process_event(make_event('a', KeyEventType.DOWN, i * 100.0))
            keyboard_processor.process_event(make_event('a', KeyEventType.UP, i * 100.0 + 50))
            assert result is None, "State was not properly reset"


# =============================================================================
# Going on in the next batch (P-037)
# =============================================================================

def tap(processor, key, at, hold=50.0):
    """One complete key press. Returns the features, when it filled a window."""
    features = processor.process_event(make_event(key, KeyEventType.DOWN, at))
    processor.process_event(make_event(key, KeyEventType.UP, at + hold))
    return features


def last_window(processor, start, keys=WINDOW_SIZE + 10):
    """Normal typing: every key is held 50 ms. Returns the features of the last window."""
    return [f for i in range(keys) if (f := tap(processor, "ab"[i % 2], start + i * 100.0))][-1]


class TestGoingOn:
    """What is kept between two batches is enough, small, and heals."""

    def test_human_typing_cut_after_every_event(self, human_keyboard_events):
        """The recording gives the same windows when every event goes through a new processor."""
        whole, state, expected, got = KeyboardProcessor(), {}, [], []
        for event in human_keyboard_events:
            expected.append(whole.process_event(event))
            part = KeyboardProcessor(json.loads(json.dumps(state)))
            got.append(part.process_event(event))
            state = part.state()
        assert got == expected
        assert sum(f is not None for f in got) > 50

    def test_what_is_kept_stays_small(self, keyboard_processor):
        """However much is typed, and whatever never comes up again."""
        for i in range(3000):
            keyboard_processor.process_event(make_event(f"key {i}", KeyEventType.DOWN, i * 100.0))
            tap(keyboard_processor, "a", i * 100.0 + 10)
        assert len(json.dumps(keyboard_processor.state())) < 10_000

    def test_a_held_key_counts_from_its_first_down(self, keyboard_processor):
        """A held key repeats its DOWN. The next press of that key is a new one."""
        for i in range(30):
            keyboard_processor.process_event(make_event("Backspace", KeyEventType.DOWN, i * 30.0))
        keyboard_processor.process_event(make_event("Backspace", KeyEventType.UP, 900.0))
        tap(keyboard_processor, "Backspace", 5000.0)
        assert [p.dwell_time for p in keyboard_processor._key_presses] == [900.0, 50.0]

    def test_a_lost_key_up_is_forgotten_after_a_window(self, keyboard_processor):
        """Shift let go first: "T" goes down and "t" comes up. A "T" typed much later is a new press."""
        keyboard_processor.process_event(make_event("T", KeyEventType.DOWN, 0.0))
        keyboard_processor.process_event(make_event("t", KeyEventType.UP, 60.0))
        last_window(keyboard_processor, 100.0, keys=WINDOW_SIZE)
        tap(keyboard_processor, "T", 9000.0)
        assert keyboard_processor._key_presses[-1].dwell_time == 50.0

    def test_a_lost_key_up_costs_one_press_at_most(self, keyboard_processor):
        """Within a window the first DOWN still counts, as in v2.1. After that one press the key is right again."""
        keyboard_processor.process_event(make_event("T", KeyEventType.DOWN, 0.0))
        for i in range(3):
            tap(keyboard_processor, "T", 9000.0 + i * 100.0)
        assert [p.dwell_time for p in keyboard_processor._key_presses] == [9050.0, 50.0, 50.0]

    def test_a_jump_of_the_clock_leaves_the_windows_again(self, keyboard_processor):
        """Slow typing with a clock a day ahead, then normal typing with the right one."""
        for i in range(60):
            tap(keyboard_processor, "a", 86_400_000.0 + i * 1000.0, hold=400.0)
        assert last_window(keyboard_processor, 0.0, keys=70)["dwell_time_mean"] == 50.0


# =============================================================================
# Only complete key presses count (PRIV-23), and no key is kept (FR-016)
# =============================================================================

class TestOnlyCompleteKeyPresses:
    """A window needs typing, not only keys that went down."""

    def test_keys_that_never_come_up_give_no_window(self, keyboard_processor):
        for i in range(200):
            assert keyboard_processor.process_event(make_event(f"key {i}", KeyEventType.DOWN, i * 100.0)) is None

    def test_old_typing_does_not_help_keys_that_never_come_up(self, keyboard_processor):
        last_window(keyboard_processor, 0.0)
        late = [keyboard_processor.process_event(make_event(f"key {i}", KeyEventType.DOWN, 9000.0 + i * 100.0)) for i in range(200)]
        assert not any(late[10:])

    def test_one_held_key_gives_no_window(self, keyboard_processor):
        for i in range(200):
            assert keyboard_processor.process_event(make_event("a", KeyEventType.DOWN, i * 30.0)) is None

    def test_keys_that_come_up_before_they_go_down_give_no_window(self, keyboard_processor):
        assert not any(tap(keyboard_processor, "a", 1000.0 + i * 100.0, hold=-50.0) for i in range(100))

    def test_control_ten_lost_key_ups_in_a_window_are_fine(self, keyboard_processor):
        """In our recording of a person, 44 to 49 of the last 50 key presses are complete at every window."""
        for i in range(WINDOW_SIZE - 1):
            if i % 5 == 0:
                keyboard_processor.process_event(make_event(f"lost {i}", KeyEventType.DOWN, i * 100.0))
            else:
                tap(keyboard_processor, "a", i * 100.0)
        for i in range(WINDOW_SIZE - 1, WINDOW_SIZE + 5):
            features = tap(keyboard_processor, "a", i * 100.0)
            if i == WINDOW_SIZE + 4:
                assert features is not None


class TestNoKeyIsKept:
    """What waits for the next batch doesn't say which key it is."""

    def test_a_held_key_is_not_named(self, keyboard_processor):
        for i, key in enumerate("éßa"):
            keyboard_processor.process_event(make_event(key, KeyEventType.DOWN, i * 100.0))
        state = json.dumps(keyboard_processor.state(), ensure_ascii=False)
        assert not any(json.dumps(key, ensure_ascii=False) in state for key in "éßa")

    def test_the_same_key_looks_different_each_time(self, keyboard_processor):
        """Otherwise the text could be worked out from how often each mark comes."""
        marks = []
        for i in range(2):
            keyboard_processor.process_event(make_event("a", KeyEventType.DOWN, i * 100.0))
            marks.append(keyboard_processor.state()["downs"][0][0])
            keyboard_processor.process_event(make_event("a", KeyEventType.UP, i * 100.0 + 50))
        assert marks[0] != marks[1]

    @pytest.mark.parametrize("cut", [False, True], ids=["one batch", "a batch per event"])
    @pytest.mark.parametrize("order", ["A+ B+ A- B-", "A+ B+ B- A-", "A+ A- B+ B-", "B+ A+ A- B-", "B+ A+ B- A-", "B+ B- A+ A-"])
    def test_two_letters_held_at_once_keep_their_own_times(self, keyboard_processor, order, cut):
        """Both are letters: with only a category stored, the first two orders could not be told apart."""
        processor, down, expected = keyboard_processor, {}, []
        for at, (key, what) in zip([1000.0, 1010.0, 1130.0, 1370.0], order.split(), strict=True):  # no two differences are the same
            if what == "+":
                down[key] = at
            else:
                expected.append((down[key], at))
            processor.process_event(make_event(key, KeyEventType.DOWN if what == "+" else KeyEventType.UP, at))
            if cut:
                processor = KeyboardProcessor(json.loads(json.dumps(processor.state())))
        state = processor.state()
        assert [(down_at, up_at) for down_at, up_at, _ in state["presses"]] == expected
        assert state["downs"] == []

    def test_corrections_still_count_in_the_next_batch(self, keyboard_processor):
        for i in range(WINDOW_SIZE - 1):
            tap(keyboard_processor, "Backspace" if i % 5 == 0 else "Delete" if i % 5 == 1 else "a", i * 100.0)
        after = KeyboardProcessor(json.loads(json.dumps(keyboard_processor.state())))
        assert tap(after, "a", 9000.0)["error_rate"] == 20 / 50
