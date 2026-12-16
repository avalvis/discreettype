import random
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from rich.console import Console
from rich.live import Live
from rich.spinner import Spinner

from .config import AppConfig, ConfigManager
from .core.analysis import format_language_name, summarize_weak_spots
from .storage.history import HistoryManager
from .storage.models import SessionResult, Snippet
from .storage.snippets import SnippetManager
from .ui.app import TypingApp
from .ui.dashboard import render_session_summary, show_analytics_dashboard
from .ui.menu import select_item
from .ui.themes import get_theme, list_themes


GITHUB_LANGUAGES = ["Python", "TypeScript", "JavaScript", "Rust", "Go", "C++", "SQL", "Bash"]


@dataclass
class ChallengeConfig:
    kind: str  # "sprint", "precision", "pace", "weak_spot"
    label: str
    time_limit_seconds: Optional[float] = None
    restart_on_mistake: bool = False
    pace_target_wpm: Optional[float] = None
    category: Optional[str] = None


def _build_menu_subtitle(history_manager: HistoryManager, config: AppConfig) -> str:
    theme_name = get_theme(config.theme).name
    try:
        stats = history_manager.get_stats()
    except Exception:
        stats = None
    if not stats:
        return f"Theme: {theme_name}  ·  Ready for first session"
    return (
        f"Today: {stats['sessions_today']}/{config.daily_goal}  ·  "
        f"Streak: {stats.get('daily_streak', 0)}d  ·  "
        f"Avg: {stats['avg_wpm']:.1f} WPM  ·  "
        f"Theme: {theme_name}"
    )


def _make_snippet_preview(snippet_bests: Dict[str, float]):
    def _preview(snippet) -> List[Tuple[str, str]]:
        lang = format_language_name(getattr(snippet, "language", ""))
        title = getattr(snippet, "title", "")
        diff = getattr(snippet, "difficulty", "medium")
        code = getattr(snippet, "code", "")
        sid = getattr(snippet, "id", "")

        diff_style = f"class:sel.badge.{diff}" if diff in {"easy", "medium", "hard"} else "class:sel.preview.meta"
        tokens: List[Tuple[str, str]] = [
            ("class:sel.preview.title", f"{title}\n"),
            ("class:sel.preview.meta", f"{lang}  ·  "),
            (diff_style, f"{diff.upper()}"),
        ]
        if sid in snippet_bests:
            tokens.append(("class:sel.preview.meta", f"  ·  PB: {snippet_bests[sid]:.1f} WPM"))
        tokens.append(("class:sel.preview.meta", f"  ·  {len(code)} chars\n\n"))

        lines = code.splitlines()
        max_lines = 16
        for idx, line in enumerate(lines[:max_lines], start=1):
            clipped = line if len(line) <= 72 else line[:69] + "..."
            tokens.append(("class:sel.item.dim", f"{idx:>2}  "))
            tokens.append(("class:sel.preview.code", f"{clipped}\n"))
        if len(lines) > max_lines:
            tokens.append(("class:sel.item.dim", f"    ... (+{len(lines) - max_lines} more lines)\n"))
        return tokens

    return _preview


def _open_settings_menu(config_manager: ConfigManager, subtitle: str) -> None:
    while True:
        config = config_manager.load()
        pace_label = f"{config.pace_target_wpm} WPM" if config.pace_target_wpm else "Auto (Your Avg)"
        items = ["theme", "mode", "goal", "pace", "back"]
        labels = [
            f"Theme           [{get_theme(config.theme).name}]",
            f"Default Mode    [{config.default_mode.upper()}]",
            f"Daily Goal      [{config.daily_goal} sessions/day]",
            f"Pace Target     [{pace_label}]",
            "Back to Main Menu",
        ]
        choice = select_item(
            "Settings & Themes",
            items,
            labels=labels,
            subtitle=subtitle,
            theme_key=config.theme,
        )
        if not choice or choice == "back":
            return

        if choice == "theme":
            themes = list_themes()
            t_labels = [
                f"{t.name:<20} — {t.description}" + ("  [active]" if t.key == config.theme else "")
                for t in themes
            ]
            selected = select_item(
                "Select Color Theme",
                [t.key for t in themes],
                labels=t_labels,
                subtitle=subtitle,
                theme_key=config.theme,
            )
            if selected:
                config.theme = selected
                config_manager.save(config)
        elif choice == "mode":
            selected = select_item(
                "Default Interaction Mode",
                ["ide", "standard"],
                labels=[
                    "IDE Mode (Auto-pairs, indentation & comment assist)",
                    "Standard (Strict character-by-character accuracy)",
                ],
                subtitle=subtitle,
                theme_key=config.theme,
            )
            if selected:
                config.default_mode = selected
                config_manager.save(config)
        elif choice == "goal":
            goals = [3, 5, 10, 15, 20]
            selected = select_item(
                "Daily Practice Goal",
                goals,
                labels=[f"{g} sessions per day" for g in goals],
                subtitle=subtitle,
                theme_key=config.theme,
            )
            if selected:
                config.daily_goal = selected
                config_manager.save(config)
        elif choice == "pace":
            sentinels = ["auto", "40", "55", "70", "85", "100"]
            p_labels = [
                "Auto (Use your historical average WPM)",
                "40 WPM target",
                "55 WPM target",
                "70 WPM target",
                "85 WPM target",
                "100 WPM target",
            ]
            selected_s = select_item(
                "Pace Target WPM",
                sentinels,
                labels=p_labels,
                subtitle=subtitle,
                theme_key=config.theme,
            )
            if selected_s:
                config.pace_target_wpm = None if selected_s == "auto" else int(selected_s)
                config_manager.save(config)


def _select_challenge(
    snippet_manager: SnippetManager,
    history_manager: HistoryManager,
    config: AppConfig,
    subtitle: str,
) -> Optional[Tuple[Snippet, ChallengeConfig]]:
    options = ["sprint_60", "sprint_120", "precision_strict", "pace", "weak_spot"]
    labels = [
        "Timed Sprint (60s)       — Chain snippets back-to-back for 60 seconds",
        "Timed Sprint (120s)      — Sustained 2-minute endurance run",
        "Zero-Error Precision     — Instant reset on any mistake until flawless",
        "Pace Target Run          — Live WPM delta against your target pace",
        "Weak-Spot Drill          — Auto-selected snippets targeting your missed keys",
    ]
    choice = select_item(
        "Practice Challenges",
        options,
        labels=labels,
        subtitle=subtitle,
        theme_key=config.theme,
    )
    if not choice:
        return None

    all_snippets = snippet_manager.load_local_snippets()
    if not all_snippets:
        return None

    if choice in {"sprint_60", "sprint_120"}:
        secs = 60.0 if choice == "sprint_60" else 120.0
        pool = [s for s in all_snippets if "drill" not in s.tags] or all_snippets
        return (
            random.choice(pool),
            ChallengeConfig(kind="sprint", label=f"{int(secs)}s Sprint", time_limit_seconds=secs),
        )

    if choice == "precision_strict":
        pool = [s for s in all_snippets if s.difficulty in {"easy", "medium"}] or all_snippets
        snippet_bests = history_manager.get_snippet_best_map()
        s_labels = [
            f"[{format_language_name(s.language):<10}] {s.title} ({s.difficulty})"
            for s in pool
        ]
        chosen = select_item(
            "Zero-Error Precision — Pick Snippet",
            pool,
            labels=s_labels,
            subtitle=subtitle,
            searchable=True,
            preview_fn=_make_snippet_preview(snippet_bests),
            theme_key=config.theme,
        )
        if not chosen:
            return None
        return (
            chosen,
            ChallengeConfig(kind="precision", label="Zero-Error Precision", restart_on_mistake=True),
        )

    if choice == "pace":
        stats = history_manager.get_stats()
        default_pace = float(config.pace_target_wpm) if config.pace_target_wpm else (
            round(stats["avg_wpm"], 1) if stats and stats["avg_wpm"] > 10 else 55.0
        )
        snippet_bests = history_manager.get_snippet_best_map()
        s_labels = [
            f"[{format_language_name(s.language):<10}] {s.title} ({s.difficulty})"
            for s in all_snippets
        ]
        chosen = select_item(
            f"Pace Target ({default_pace:.0f} WPM) — Pick Snippet",
            all_snippets,
            labels=s_labels,
            subtitle=subtitle,
            searchable=True,
            preview_fn=_make_snippet_preview(snippet_bests),
            theme_key=config.theme,
        )
        if not chosen:
            return None
        return (
            chosen,
            ChallengeConfig(kind="pace", label=f"Pace {default_pace:.0f} WPM", pace_target_wpm=default_pace),
        )

    if choice == "weak_spot":
        stats = history_manager.get_stats()
        weak_cats: List[str] = []
        if stats:
            summary = summarize_weak_spots(stats.get("error_categories", {}), stats.get("missed_chars", {}))
            weak_cats = [cat for cat, _, _ in summary["top_categories"]]
        targeted = snippet_manager.get_weak_spot_snippets(weak_cats, limit=8)
        snippet_bests = history_manager.get_snippet_best_map()
        header = (
            f"Weak-Spot Drill (Targeting: {', '.join(weak_cats)})"
            if weak_cats
            else "Weak-Spot Drill (Symbol-Rich Snippets)"
        )
        s_labels = [
            f"[{format_language_name(s.language):<10}] {s.title} ({s.difficulty})"
            for s in targeted
        ]
        chosen = select_item(
            header,
            targeted,
            labels=s_labels,
            subtitle=subtitle,
            searchable=True,
            preview_fn=_make_snippet_preview(snippet_bests),
            theme_key=config.theme,
        )
        if not chosen:
            return None
        return (chosen, ChallengeConfig(kind="weak_spot", label="Weak-Spot Drill"))

    return None


def show_main_menu(
    console: Console,
    snippet_manager: SnippetManager,
    history_manager: Optional[HistoryManager] = None,
    config_manager: Optional[ConfigManager] = None,
):
    history_manager = history_manager or HistoryManager()
    config_manager = config_manager or ConfigManager()

    try:
        while True:
            config = config_manager.load()
            subtitle = _build_menu_subtitle(history_manager, config)
            categories = snippet_manager.get_categories()
            menu_items = categories + [
                "Practice Challenges",
                "Analytics & History",
                "Settings & Themes",
                "Exit",
            ]

            choice = select_item(
                "Select Practice Track",
                menu_items,
                subtitle=subtitle,
                theme_key=config.theme,
            )

            if not choice or choice == "Exit":
                return None

            if choice == "Analytics & History":
                show_analytics_dashboard(console, history_manager, config)
                continue

            if choice == "Settings & Themes":
                _open_settings_menu(config_manager, subtitle)
                continue

            if choice == "Practice Challenges":
                challenge_sel = _select_challenge(snippet_manager, history_manager, config, subtitle)
                if not challenge_sel:
                    continue
                return challenge_sel

            category = choice

            if category == "GitHub Explorer":
                selected_lang = select_item(
                    "Select a language to explore on GitHub",
                    GITHUB_LANGUAGES,
                    subtitle=subtitle,
                    theme_key=config.theme,
                )
                if not selected_lang:
                    continue

                console.clear()
                with Live(
                    Spinner("dots", text=f" Fetching random {selected_lang} snippet from GitHub..."),
                    console=console,
                    transient=True,
                ):
                    snippet = snippet_manager.fetch_random_github_snippet(selected_lang)

                if not snippet:
                    console.print(
                        "[red]Error: Could not fetch snippet. Check your connection or try a different language.[/red]"
                    )
                    continue
                return (snippet, selected_lang)

            # Local categories
            snippets = snippet_manager.get_snippets_by_category(category)
            if not snippets:
                continue

            snippet_bests = history_manager.get_snippet_best_map()
            labels = []
            for s in snippets:
                lang_name = format_language_name(s.language)
                sid = getattr(s, "id", "")
                pb = f"  · PB {snippet_bests[sid]:.0f}" if sid in snippet_bests else ""
                labels.append(f"[{lang_name:<10}] {s.title} ({s.difficulty}){pb}")

            selected_snippet = select_item(
                f"{category}  ({len(snippets)} snippets)",
                snippets,
                labels=labels,
                subtitle=subtitle,
                searchable=True,
                preview_fn=_make_snippet_preview(snippet_bests),
                theme_key=config.theme,
            )
            if not selected_snippet:
                continue
            return (selected_snippet, None)
    except (KeyboardInterrupt, EOFError):
        return None


def show_results(
    console: Console,
    result: SessionResult,
    history_manager: HistoryManager,
    config_manager: Optional[ConfigManager] = None,
):
    config_manager = config_manager or ConfigManager()
    try:
        console.clear()
        config = config_manager.load()

        # Check personal best BEFORE saving so [NEW BEST] is accurate
        prev_best: Optional[float] = None
        if hasattr(history_manager, "get_snippet_best_map"):
            try:
                prev_best = history_manager.get_snippet_best_map().get(result.snippet_id)
            except Exception:
                prev_best = None

        history_manager.save_result(result)
        stats = history_manager.get_stats(current_language=result.language)

        render_session_summary(
            console=console,
            result=result,
            stats=stats,
            previous_snippet_best=prev_best,
            config=config,
        )

        choice = select_item(
            "What next?",
            ["Retry Snippet", "Next Snippet", "Practice Weak Spots", "Main Menu", "Exit"],
            full_screen=False,
            erase_when_done=False,
            theme_key=config.theme,
        )
        if not choice or choice == "Exit":
            return False
        if choice == "Retry Snippet":
            return "retry"
        if choice == "Next Snippet":
            return "next"
        if choice == "Practice Weak Spots":
            return "weak_spots"
        return "menu"
    except (KeyboardInterrupt, EOFError):
        return False


def _run_sprint_session(
    initial_snippet: Snippet,
    mode: str,
    challenge: ChallengeConfig,
    snippet_manager: SnippetManager,
    theme_key: str,
) -> Optional[SessionResult]:
    """Run a chained multi-snippet Timed Sprint until the clock expires."""
    time_limit = challenge.time_limit_seconds or 60.0
    pool = [s for s in snippet_manager.load_local_snippets() if "drill" not in s.tags]
    if not pool:
        pool = [initial_snippet]

    current = initial_snippet
    total_chars = 0
    total_elapsed = 0.0
    total_errors = 0
    total_corrected = 0
    best_streak = 0
    merged_categories: Dict[str, int] = {}
    merged_missed: Dict[str, int] = {}
    snippets_completed = 0

    while total_elapsed < time_limit:
        app = TypingApp(
            current,
            mode=mode,
            allow_refresh=False,
            theme_key=theme_key,
            challenge="sprint",
            time_limit_seconds=time_limit,
            sprint_chars_offset=total_chars,
            sprint_elapsed_offset=total_elapsed,
        )
        outcome = app.run()
        if outcome is None:
            return None

        timed_out = False
        if isinstance(outcome, tuple) and outcome[0] == "sprint_timeout":
            timed_out = True
            part: SessionResult = outcome[1]
            part_chars = app.buffer.cursor_position
        else:
            part = outcome
            part_chars = len(current.code)
            snippets_completed += 1

        total_chars += part_chars
        total_elapsed += part.completion_time
        total_errors += part.errors
        total_corrected += part.corrected_errors
        best_streak = max(best_streak, part.max_streak)
        for k, v in part.error_categories.items():
            merged_categories[k] = merged_categories.get(k, 0) + v
        for k, v in part.missed_chars.items():
            merged_missed[k] = merged_missed.get(k, 0) + v

        if timed_out or total_elapsed >= time_limit:
            break

        next_candidates = [s for s in pool if s.id != current.id]
        current = random.choice(next_candidates) if next_candidates else current

    duration_mins = max(total_elapsed, 0.1) / 60.0
    wpm = (total_chars / 5.0) / duration_mins if total_chars > 0 else 0.0
    total_attempts = total_chars + total_errors
    accuracy = ((total_attempts - total_errors) / total_attempts) * 100.0 if total_attempts > 0 else 0.0

    return SessionResult(
        snippet_id=f"sprint-{int(time_limit)}s",
        timestamp=time.time(),
        wpm=wpm,
        accuracy=accuracy,
        errors=total_errors,
        corrected_errors=total_corrected,
        completion_time=total_elapsed,
        language="mixed" if snippets_completed > 1 else initial_snippet.language,
        mode=mode,
        challenge=f"sprint-{int(time_limit)}s ({snippets_completed} done)",
        max_streak=best_streak,
        error_categories=merged_categories,
        missed_chars=merged_missed,
    )


def main() -> None:
    console = Console()
    snippet_manager = SnippetManager()
    history_manager = HistoryManager()
    config_manager = ConfigManager()
    should_exit = False

    while True:
        selection = show_main_menu(console, snippet_manager)
        if not selection:
            break

        selected_snippet, second_arg = selection
        github_language: Optional[str] = second_arg if isinstance(second_arg, str) else None
        challenge: Optional[ChallengeConfig] = second_arg if isinstance(second_arg, ChallengeConfig) else None

        config = config_manager.load()

        # Select Interaction Mode (default mode shown first)
        ide_opt = ("ide", "IDE Mode (Auto-pairs, indentation & comment assist)")
        std_opt = ("standard", "Standard (Strict character-by-character accuracy)")
        modes = [ide_opt, std_opt] if config.default_mode == "ide" else [std_opt, ide_opt]

        mode_choice = select_item(
            "Select Interaction Mode",
            [m[0] for m in modes],
            labels=[m[1] for m in modes],
        )

        if not mode_choice:
            continue

        while True:
            if challenge and challenge.kind == "sprint":
                result = _run_sprint_session(
                    initial_snippet=selected_snippet,
                    mode=mode_choice,
                    challenge=challenge,
                    snippet_manager=snippet_manager,
                    theme_key=config.theme,
                )
            elif challenge:
                app = TypingApp(
                    selected_snippet,
                    mode=mode_choice,
                    allow_refresh=True,
                    theme_key=config.theme,
                    challenge=challenge.kind,
                    pace_target_wpm=challenge.pace_target_wpm,
                    restart_on_mistake=challenge.restart_on_mistake,
                )
                result = app.run()
            else:
                # Allow F5 snippet switching in both GitHub Explorer and local categories
                app = TypingApp(
                    selected_snippet,
                    mode=mode_choice,
                    allow_refresh=True,
                )
                result = app.run()

            if result == "refresh_snippet":
                if github_language:
                    with Live(
                        Spinner("dots", text=f" Fetching another {github_language} snippet from GitHub..."),
                        console=console,
                        transient=True,
                    ):
                        refreshed = snippet_manager.fetch_random_github_snippet(github_language)
                        if refreshed and getattr(refreshed, "id", None) == getattr(selected_snippet, "id", None):
                            refreshed = snippet_manager.fetch_random_github_snippet(github_language) or refreshed
                    if refreshed:
                        selected_snippet = refreshed
                else:
                    nxt = snippet_manager.get_next_snippet(selected_snippet)
                    if nxt:
                        selected_snippet = nxt
                continue

            if result:
                action = show_results(console, result, history_manager)
                if not action:
                    should_exit = True
                    break
                if action == "retry":
                    continue
                if action == "next":
                    if github_language:
                        with Live(
                            Spinner("dots", text=f" Fetching another {github_language} snippet from GitHub..."),
                            console=console,
                            transient=True,
                        ):
                            refreshed = snippet_manager.fetch_random_github_snippet(github_language)
                        if refreshed:
                            selected_snippet = refreshed
                    else:
                        nxt = snippet_manager.get_next_snippet(selected_snippet)
                        if nxt:
                            selected_snippet = nxt
                    continue
                if action == "weak_spots":
                    stats = history_manager.get_stats()
                    weak_cats = []
                    if stats:
                        summary = summarize_weak_spots(
                            stats.get("error_categories", {}),
                            stats.get("missed_chars", {}),
                        )
                        weak_cats = [cat for cat, _, _ in summary["top_categories"]]
                    targeted = snippet_manager.get_weak_spot_snippets(
                        weak_cats, exclude_id=selected_snippet.id, limit=5
                    )
                    if targeted:
                        selected_snippet = targeted[0]
                        github_language = None
                        challenge = ChallengeConfig(kind="weak_spot", label="Weak-Spot Drill")
                        continue
                break

            # Cancelled session
            break

        if should_exit:
            break

    console.print("\n[dim]Session ended. Happy coding.[/dim]")


if __name__ == "__main__":
    main()
