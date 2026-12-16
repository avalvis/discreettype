import json
import time
from pathlib import Path

from typing_tool.config import AppConfig, ConfigManager
from typing_tool.core.analysis import (
    classify_error,
    format_language_name,
    score_code_for_weak_spots,
    summarize_weak_spots,
)
from typing_tool.storage.github_api import extract_clean_snippet_window
from typing_tool.storage.history import HistoryManager
from typing_tool.storage.models import SessionResult
from typing_tool.storage.snippets import SnippetManager
from typing_tool.ui.dashboard import render_sparkline
from typing_tool.ui.themes import build_menu_style_dict, build_typing_style_dict, list_themes


def test_error_classification_and_weak_spot_summary():
    assert classify_error("(", "[") == "brackets"
    assert classify_error('"', "'") == "quotes"
    assert classify_error(":", ";") == "punctuation"
    assert classify_error("=", "-") == "operators"
    assert classify_error(" ", "a") == "indentation"
    assert classify_error("7", "8") == "numbers"
    assert classify_error("S", "s") == "case_mismatch"
    assert classify_error("x", "y") == "identifiers"

    summary = summarize_weak_spots(
        {"brackets": 4, "operators": 2, "quotes": 1},
        {"{": 3, "}": 1, "=": 2},
    )
    assert summary["top_categories"][0][0] == "brackets"
    assert summary["top_chars"][0] == ("{", 3)
    assert summary["tip"] is not None


def test_format_language_name():
    assert format_language_name("sql") == "SQL"
    assert format_language_name("typescript") == "TypeScript"
    assert format_language_name("cpp") == "C++"
    assert format_language_name("python") == "Python"


def test_history_manager_skips_corrupt_entries_and_computes_streak_and_trend(tmp_path: Path):
    path = tmp_path / "history.json"
    now = time.time()
    yesterday = now - 86400

    raw = [
        {
            "snippet_id": "py-hello",
            "timestamp": yesterday,
            "wpm": 40.0,
            "accuracy": 95.0,
            "errors": 2,
            "corrected_errors": 2,
            "completion_time": 20.0,
            "language": "python",
            "error_categories": {"brackets": 2},
            "missed_chars": {"(": 2},
        },
        {"corrupt": True},  # should be skipped cleanly
        {
            "snippet_id": "py-hello",
            "timestamp": now,
            "wpm": 55.0,
            "accuracy": 98.0,
            "errors": 1,
            "corrected_errors": 1,
            "completion_time": 15.0,
            "language": "python",
            "error_categories": {"operators": 1},
            "missed_chars": {"=": 1},
        },
    ]
    path.write_text(json.dumps(raw), encoding="utf-8")

    hm = HistoryManager(storage_path=path)
    loaded = hm.load_history()
    assert len(loaded) == 2

    stats = hm.get_stats(current_language="python")
    assert stats is not None
    assert stats["total_sessions"] == 2
    assert stats["best_wpm"] == 55.0
    assert stats["daily_streak"] == 2
    # Trend for 2 sessions compares latest (55) vs prior (40) = +15.0 (not 0.0)
    assert stats["trend_wpm"] == 15.0
    assert stats["error_categories"] == {"brackets": 2, "operators": 1}
    assert stats["snippet_bests"]["py-hello"] == 55.0


def test_curated_snippets_load_without_cross_language_leaks():
    sm = SnippetManager()
    all_snippets = sm.load_local_snippets()
    assert len(all_snippets) >= 45

    py_snippets = sm.get_snippets_by_category("Python")
    assert py_snippets and all(s.language == "python" for s in py_snippets)

    web_snippets = sm.get_snippets_by_category("Web Development (TS/JS)")
    assert web_snippets and all(s.language in {"typescript", "javascript"} for s in web_snippets)

    sys_snippets = sm.get_snippets_by_category("Systems (Rust / Go / C++)")
    assert sys_snippets and all(s.language in {"rust", "go", "cpp"} for s in sys_snippets)

    drills = sm.get_snippets_by_category("Symbol & Pattern Drills")
    assert len(drills) >= 5
    assert all("drill" in s.tags for s in drills)

    # Weak-spot ranking prefers bracket-heavy code when brackets is weak
    ranked = sm.get_weak_spot_snippets(["brackets"], limit=5)
    assert len(ranked) == 5
    assert score_code_for_weak_spots(ranked[0].code, ["brackets"]) >= score_code_for_weak_spots(
        ranked[-1].code, ["brackets"]
    )


def test_github_snippet_window_filter_rejects_comments_and_minified():
    comment_only = ["# comment line"] * 20
    assert extract_clean_snippet_window(comment_only) is None

    minified = ["const x = " + "a" * 150 + ";"] * 15
    assert extract_clean_snippet_window(minified) is None

    good = [
        "def compute(items):",
        "    total = 0",
        "    for item in items:",
        "        if item > 0:",
        "            total += item * 2",
        "    return total",
        "",
        "def main():",
        "    values = [1, 2, 3, 4, 5]",
        "    print(compute(values))",
        "    return 0",
    ]
    extracted = extract_clean_snippet_window(good)
    assert extracted is not None
    _, code = extracted
    assert "def compute(items):" in code


def test_config_roundtrip_themes_and_sparkline(tmp_path: Path):
    cm = ConfigManager(config_path=tmp_path / "config.json")
    cfg = AppConfig(theme="tokyo_night", default_mode="standard", daily_goal=10, pace_target_wpm=70)
    cm.save(cfg)
    reloaded = cm.load()
    assert reloaded == cfg

    for theme in list_themes():
        assert "typing.cursor.incorrect" in build_typing_style_dict(theme)
        assert "menu.selected" in build_menu_style_dict(theme)

    spark = render_sparkline([30.0, 45.0, 60.0, 50.0, 75.0])
    assert len(spark) == 5
    assert spark[0] == "▁"
    assert spark[-1] == "█"
