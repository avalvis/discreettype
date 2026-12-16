import time
from typing import Dict, Optional, Set
from ..storage.models import SessionResult
from .analysis import classify_error


class TypingSession:
    def __init__(self, snippet_id: str, target_text: str, language: str):
        self.snippet_id = snippet_id
        self.target_text = target_text
        self.language = language

        self.start_time: Optional[float] = None
        self.end_time: Optional[float] = None
        self._pause_started_at: Optional[float] = None
        self._paused_total: float = 0.0

        self.errors = 0
        self.corrected_errors = 0
        self.last_text = ""

        # Track which indices have been incorrectly typed at least once
        self.miskeyed_indices: Set[int] = set()

        # Streak & fine-grained weak-spot telemetry
        self.current_streak: int = 0
        self.max_streak: int = 0
        self.error_categories: Dict[str, int] = {}
        self.missed_chars: Dict[str, int] = {}

    def start(self) -> None:
        if self.start_time is None:
            self.start_time = time.time()

    def pause(self) -> None:
        """Freeze elapsed session time (e.g. while Boss Mode is active)."""
        if self.start_time is not None and self.end_time is None and self._pause_started_at is None:
            self._pause_started_at = time.time()

    def resume(self) -> None:
        """Resume elapsed session time after a pause."""
        if self._pause_started_at is not None:
            self._paused_total += max(0.0, time.time() - self._pause_started_at)
            self._pause_started_at = None

    def end(self) -> None:
        self.resume()
        if self.end_time is None:
            self.end_time = time.time()

    def record_keystroke(self, pos: int, expected: str, typed: str, is_correct: bool) -> None:
        """Record a single typed attempt at index `pos` with weak-spot classification."""
        if self.start_time is None:
            self.start()

        if is_correct:
            if pos in self.miskeyed_indices:
                self.corrected_errors += 1
                self.miskeyed_indices.remove(pos)
            self.current_streak += 1
            if self.current_streak > self.max_streak:
                self.max_streak = self.current_streak
        else:
            self.current_streak = 0
            if pos not in self.miskeyed_indices:
                self.errors += 1
                self.miskeyed_indices.add(pos)
                cat = classify_error(expected, typed)
                self.error_categories[cat] = self.error_categories.get(cat, 0) + 1
                self.missed_chars[expected] = self.missed_chars.get(expected, 0) + 1

    def update_progress(self, current_text: str) -> None:
        if not self.start_time:
            self.start()

        # If text got shorter, user backspaced
        if len(current_text) < len(self.last_text):
            pass
        elif len(current_text) > len(self.last_text):
            # User typed new characters
            for i in range(len(self.last_text), len(current_text)):
                if i < len(self.target_text):
                    expected = self.target_text[i]
                    typed = current_text[i]
                    self.record_keystroke(i, expected, typed, typed == expected)

        self.last_text = current_text

    @property
    def duration(self) -> float:
        if not self.start_time:
            return 0.0
        if self.end_time is not None:
            end = self.end_time
            active_pause = 0.0
        elif self._pause_started_at is not None:
            end = self._pause_started_at
            active_pause = 0.0
        else:
            end = time.time()
            active_pause = 0.0
        return max(0.0, (end - self.start_time) - self._paused_total - active_pause)

    def live_wpm(self, chars_completed: int) -> float:
        duration_mins = self.duration / 60.0
        if duration_mins <= 0.0 or chars_completed <= 0:
            return 0.0
        return (chars_completed / 5.0) / duration_mins

    def live_accuracy(self, chars_completed: int) -> float:
        total_attempts = chars_completed + self.errors
        if total_attempts <= 0:
            return 100.0
        return max(0.0, ((total_attempts - self.errors) / total_attempts) * 100.0)

    def get_metrics(
        self,
        chars_completed: Optional[int] = None,
        mode: str = "standard",
        challenge: Optional[str] = None,
    ) -> SessionResult:
        char_count = len(self.target_text) if chars_completed is None else max(0, chars_completed)
        duration_mins = self.duration / 60.0
        wpm = (char_count / 5.0) / duration_mins if duration_mins > 0 else 0.0

        total_attempts = char_count + self.errors
        accuracy = ((total_attempts - self.errors) / total_attempts) * 100.0 if total_attempts > 0 else 0.0

        return SessionResult(
            snippet_id=self.snippet_id,
            timestamp=self.start_time or time.time(),
            wpm=wpm,
            accuracy=accuracy,
            errors=self.errors,
            corrected_errors=self.corrected_errors,
            completion_time=self.duration,
            language=self.language,
            mode=mode,
            challenge=challenge,
            max_streak=self.max_streak,
            error_categories=dict(self.error_categories),
            missed_chars=dict(self.missed_chars),
        )
