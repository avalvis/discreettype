import datetime
import json
import time
from pathlib import Path
from typing import Dict, List, Optional
from pydantic import ValidationError
from .models import SessionResult


class HistoryManager:
    def __init__(self, storage_path: Path = Path.home() / ".typing_tool" / "history.json"):
        self.storage_path = storage_path
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)

    def save_result(self, result: SessionResult) -> None:
        history = self.load_history()
        history.append(result)

        data = [r.model_dump() for r in history]
        self.storage_path.write_text(json.dumps(data, indent=4), encoding="utf-8")

    def load_history(self) -> List[SessionResult]:
        if not self.storage_path.exists():
            return []

        try:
            raw = json.loads(self.storage_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return []

        if not isinstance(raw, list):
            return []

        results: List[SessionResult] = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            try:
                results.append(SessionResult(**item))
            except (ValidationError, TypeError, KeyError):
                # Skip corrupt entries instead of discarding valid history
                continue
        return results

    @staticmethod
    def _compute_daily_streak(history: List[SessionResult]) -> int:
        """Count consecutive calendar days (ending today or yesterday) with >= 1 session."""
        if not history:
            return 0

        practice_days = {
            datetime.date.fromtimestamp(r.timestamp)
            for r in history
            if r.timestamp > 0
        }
        if not practice_days:
            return 0

        today = datetime.date.today()
        cursor = today if today in practice_days else (today - datetime.timedelta(days=1))
        if cursor not in practice_days:
            return 0

        streak = 0
        while cursor in practice_days:
            streak += 1
            cursor -= datetime.timedelta(days=1)
        return streak

    def get_snippet_best_map(self) -> Dict[str, float]:
        """Return mapping of snippet_id -> best recorded WPM."""
        best: Dict[str, float] = {}
        for r in self.load_history():
            prev = best.get(r.snippet_id, 0.0)
            if r.wpm > prev:
                best[r.snippet_id] = r.wpm
        return best

    def get_stats(self, current_language: Optional[str] = None) -> Optional[dict]:
        history = self.load_history()
        if not history:
            return None

        n = len(history)
        avg_wpm = sum(r.wpm for r in history) / n
        avg_accuracy = sum(r.accuracy for r in history) / n
        best_wpm = max(r.wpm for r in history)
        best_accuracy = max(r.accuracy for r in history)
        total_time_minutes = sum(r.completion_time for r in history) / 60.0

        # Trend: last 5 vs all-time avg when >= 5 sessions, otherwise latest vs prior avg
        if n >= 5:
            recent = history[-5:]
            recent_avg_wpm = sum(r.wpm for r in recent) / len(recent)
            trend_wpm = recent_avg_wpm - avg_wpm
        elif n >= 2:
            prior_avg = sum(r.wpm for r in history[:-1]) / (n - 1)
            recent_avg_wpm = history[-1].wpm
            trend_wpm = recent_avg_wpm - prior_avg
        else:
            recent_avg_wpm = avg_wpm
            trend_wpm = 0.0

        # Today's sessions & daily consistency streak
        today_start = time.mktime(time.localtime()[:3] + (0, 0, 0, 0, 0, -1))
        sessions_today = sum(1 for r in history if r.timestamp >= today_start)
        daily_streak = self._compute_daily_streak(history)

        # Per-language breakdown & aggregated weak spots
        by_language: Dict[str, dict] = {}
        all_error_categories: Dict[str, int] = {}
        all_missed_chars: Dict[str, int] = {}
        snippet_bests: Dict[str, float] = {}

        for r in history:
            lang = r.language.lower()
            if lang not in by_language:
                by_language[lang] = {
                    "wpm_total": 0.0,
                    "accuracy_total": 0.0,
                    "sessions": 0,
                    "best_wpm": 0.0,
                }
            by_language[lang]["wpm_total"] += r.wpm
            by_language[lang]["accuracy_total"] += r.accuracy
            by_language[lang]["sessions"] += 1
            by_language[lang]["best_wpm"] = max(by_language[lang]["best_wpm"], r.wpm)

            if r.wpm > snippet_bests.get(r.snippet_id, 0.0):
                snippet_bests[r.snippet_id] = r.wpm

            for cat, cnt in r.error_categories.items():
                all_error_categories[cat] = all_error_categories.get(cat, 0) + cnt
            for ch, cnt in r.missed_chars.items():
                all_missed_chars[ch] = all_missed_chars.get(ch, 0) + cnt

        lang_stats = {
            lang: {
                "avg_wpm": d["wpm_total"] / d["sessions"],
                "avg_accuracy": d["accuracy_total"] / d["sessions"],
                "best_wpm": d["best_wpm"],
                "sessions": d["sessions"],
            }
            for lang, d in by_language.items()
        }

        current_lang_stats = lang_stats.get(current_language.lower()) if current_language else None

        return {
            "avg_wpm": avg_wpm,
            "avg_accuracy": avg_accuracy,
            "best_wpm": best_wpm,
            "best_accuracy": best_accuracy,
            "total_sessions": n,
            "total_time_minutes": total_time_minutes,
            "sessions_today": sessions_today,
            "daily_streak": daily_streak,
            "trend_wpm": trend_wpm,
            "recent_avg_wpm": recent_avg_wpm,
            "recent_wpm_history": [r.wpm for r in history[-15:]],
            "by_language": lang_stats,
            "current_lang_stats": current_lang_stats,
            "error_categories": all_error_categories,
            "missed_chars": all_missed_chars,
            "snippet_bests": snippet_bests,
        }
