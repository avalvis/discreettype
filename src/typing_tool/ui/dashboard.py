from typing import List, Optional
from rich.columns import Columns
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from ..config import AppConfig
from ..core.analysis import format_language_name, summarize_weak_spots
from ..storage.history import HistoryManager
from ..storage.models import SessionResult


SPARK_BLOCKS = "▁▂▃▄▅▆▇█"


def render_sparkline(values: List[float]) -> str:
    """Render a compact Unicode sparkline for recent WPM history."""
    if not values:
        return ""
    lo = min(values)
    hi = max(values)
    if hi - lo < 1e-6:
        return SPARK_BLOCKS[len(SPARK_BLOCKS) // 2] * len(values)
    chars = []
    scale = len(SPARK_BLOCKS) - 1
    for v in values:
        idx = int(round(((v - lo) / (hi - lo)) * scale))
        chars.append(SPARK_BLOCKS[max(0, min(scale, idx))])
    return "".join(chars)


def _goal_bar(done: int, goal: int, width: int = 10) -> str:
    filled = min(width, int(round((done / max(goal, 1)) * width)))
    return f"[green]{'█' * filled}[/green][dim]{'░' * (width - filled)}[/dim]"


def render_session_summary(
    console: Console,
    result: SessionResult,
    stats: Optional[dict],
    previous_snippet_best: Optional[float] = None,
    config: Optional[AppConfig] = None,
) -> None:
    """Render a clean, Monkeytype-inspired post-session breakdown."""
    config = config or AppConfig()

    is_new_pb = previous_snippet_best is not None and result.wpm > previous_snippet_best and result.wpm > 0
    badge = "  [bold yellow]NEW BEST[/bold yellow]" if is_new_pb else ""
    if result.challenge:
        challenge_tag = f"  [dim]·  {result.challenge.upper()}[/dim]"
    else:
        challenge_tag = ""

    console.print(
        Panel.fit(
            f"[bold green]Session Complete[/bold green]{badge}{challenge_tag}",
            border_style="green",
        )
    )

    # 1. Current session metrics
    session_table = Table(box=None, show_header=False, padding=(0, 2))
    session_table.add_column("Metric", style="cyan")
    session_table.add_column("Value", style="bold white")
    wpm_val = f"[bold bright_cyan]{result.wpm:.1f}[/bold bright_cyan]"
    if is_new_pb and previous_snippet_best:
        wpm_val += f"  [dim](prev {previous_snippet_best:.1f})[/dim]"
    session_table.add_row("WPM", wpm_val)

    acc_color = "green" if result.accuracy >= 97 else "yellow" if result.accuracy >= 92 else "red"
    session_table.add_row("Accuracy", f"[{acc_color}]{result.accuracy:.1f}%[/{acc_color}]")
    session_table.add_row("Time", f"{result.completion_time:.1f}s")

    errors_str = f"[red]{result.errors}[/red]" if result.errors else "[green]0[/green]"
    if result.corrected_errors:
        errors_str += f"  ([dim]{result.corrected_errors} corrected[/dim])"
    session_table.add_row("Errors", errors_str)

    if result.max_streak > 0:
        session_table.add_row("Best Streak", f"[bold yellow]{result.max_streak}[/bold yellow] chars")
    session_table.add_row(
        "Language / Mode",
        f"{format_language_name(result.language)}  [dim]({result.mode.upper()})[/dim]",
    )

    session_panel = Panel(session_table, title="This Session", border_style="green")

    # 2. Improvement / Weak-Spot Analysis panel
    analysis = summarize_weak_spots(result.error_categories, result.missed_chars)
    if analysis["total_categorized"] > 0:
        weak_lines: List[str] = []
        for _, label, count in analysis["top_categories"]:
            weak_lines.append(f"[bold]{count:>2}×[/bold]  {label}")
        if analysis["top_chars"]:
            chars_fmt = "   ".join(f"[red]{ch}[/red]×{cnt}" for ch, cnt in analysis["top_chars"])
            weak_lines.append(f"\n[dim]Missed keys:[/dim] {chars_fmt}")
        if analysis["tip"]:
            weak_lines.append(f"\n[dim]Focus:[/dim] {analysis['tip']}")
        analysis_panel = Panel("\n".join(weak_lines), title="Improvement Analysis", border_style="yellow")
    else:
        analysis_panel = Panel(
            "[green]Clean run — zero mistakes recorded.[/green]\n[dim]Try raising pace or switching to a harder snippet.[/dim]",
            title="Improvement Analysis",
            border_style="dim",
        )

    console.print(Columns([session_panel, analysis_panel], equal=False, expand=True))

    # 3. Historical Trends + Consistency Streak
    if stats and stats["total_sessions"] >= 1:
        trend = stats["trend_wpm"]
        trend_str = (
            f"[green]+{trend:.1f}[/green]" if trend > 0.5
            else f"[red]{trend:.1f}[/red]" if trend < -0.5
            else "[dim]~0.0[/dim]"
        )
        goal_done = stats["sessions_today"]
        goal_target = config.daily_goal
        streak = stats.get("daily_streak", 0)
        spark = render_sparkline(stats.get("recent_wpm_history", []))

        alltime_lines = [
            f"Average:  [bold]{stats['avg_wpm']:.1f} WPM[/bold]  |  [bold]{stats['avg_accuracy']:.1f}% Acc[/bold]   "
            f"Best: [bold yellow]{stats['best_wpm']:.1f} WPM[/bold yellow]",
            f"Trend:    {trend_str} WPM   [dim]Recent:[/dim] [cyan]{spark}[/cyan]",
            f"Today:    {_goal_bar(goal_done, goal_target)} {goal_done}/{goal_target} sessions   "
            f"[dim]|[/dim]   Streak: [bold yellow]{streak}d[/bold yellow]   "
            f"[dim]|[/dim]   Total: {stats['total_sessions']} ({stats['total_time_minutes']:.0f} min)",
        ]
        console.print(Panel("\n".join(alltime_lines), title="Progress & Consistency", border_style="dim"))

        lang_s = stats.get("current_lang_stats")
        if lang_s and lang_s["sessions"] > 1:
            lang_name = format_language_name(result.language)
            lang_lines = [
                f"[bold]{lang_name}[/bold] — {lang_s['sessions']} sessions   "
                f"Avg: [bold]{lang_s['avg_wpm']:.1f} WPM[/bold]   "
                f"Best: [bold yellow]{lang_s['best_wpm']:.1f} WPM[/bold yellow]   "
                f"Acc: {lang_s['avg_accuracy']:.1f}%",
            ]
            console.print(Panel("\n".join(lang_lines), title=f"{lang_name} Stats", border_style="blue"))


def show_analytics_dashboard(
    console: Console,
    history_manager: HistoryManager,
    config: Optional[AppConfig] = None,
) -> None:
    """Full-screen Rich analytics view accessible from the main menu."""
    config = config or AppConfig()
    console.clear()
    stats = history_manager.get_stats()

    console.print(
        Panel.fit(
            "[bold cyan]Performance Analytics & Weak-Spot Report[/bold cyan]",
            border_style="cyan",
        )
    )

    if not stats:
        console.print(
            Panel(
                "No completed sessions recorded yet.\n[dim]Finish your first snippet to unlock trends and weak-spot analysis.[/dim]",
                border_style="dim",
            )
        )
        console.input("\n[dim]Press Enter to return to menu...[/dim]")
        return

    # Overview & sparkline
    recent = stats.get("recent_wpm_history", [])
    spark = render_sparkline(recent)
    spark_range = f"min {min(recent):.1f} / max {max(recent):.1f} WPM" if recent else ""
    overview_lines = [
        f"Total Sessions: [bold]{stats['total_sessions']}[/bold]   |   "
        f"Practice Time: [bold]{stats['total_time_minutes']:.1f} min[/bold]   |   "
        f"Daily Streak: [bold yellow]{stats.get('daily_streak', 0)} day(s)[/bold yellow]",
        f"All-Time Avg:   [bold]{stats['avg_wpm']:.1f} WPM[/bold]  ({stats['avg_accuracy']:.1f}% acc)   |   "
        f"Personal Best: [bold yellow]{stats['best_wpm']:.1f} WPM[/bold yellow]",
        f"Daily Goal:     {_goal_bar(stats['sessions_today'], config.daily_goal)} "
        f"{stats['sessions_today']}/{config.daily_goal} today",
        f"Recent WPM:     [bright_cyan]{spark}[/bright_cyan]  [dim]({spark_range})[/dim]",
    ]
    console.print(Panel("\n".join(overview_lines), title="Overview", border_style="cyan"))

    # Per-language table
    lang_table = Table(title="Language Breakdown", box=None, padding=(0, 2))
    lang_table.add_column("Language", style="bold cyan")
    lang_table.add_column("Sessions", justify="right")
    lang_table.add_column("Avg WPM", justify="right")
    lang_table.add_column("Best WPM", justify="right", style="bold yellow")
    lang_table.add_column("Avg Accuracy", justify="right")

    by_lang = sorted(
        stats["by_language"].items(),
        key=lambda item: (-item[1]["sessions"], item[0]),
    )
    for lang_key, data in by_lang:
        lang_table.add_row(
            format_language_name(lang_key),
            str(data["sessions"]),
            f"{data['avg_wpm']:.1f}",
            f"{data['best_wpm']:.1f}",
            f"{data['avg_accuracy']:.1f}%",
        )
    console.print(Panel(lang_table, border_style="dim"))

    # Aggregated weak spots
    weak = summarize_weak_spots(stats.get("error_categories", {}), stats.get("missed_chars", {}), top_n=5)
    if weak["total_categorized"] > 0:
        lines = [f"[bold]{count:>3}×[/bold]  {label}" for _, label, count in weak["top_categories"]]
        if weak["top_chars"]:
            chars_fmt = "   ".join(f"[red]{ch}[/red]×{cnt}" for ch, cnt in weak["top_chars"])
            lines.append(f"\n[dim]Most missed characters:[/dim] {chars_fmt}")
        if weak["tip"]:
            lines.append(f"\n[dim]Recommended focus:[/dim] {weak['tip']}")
        console.print(Panel("\n".join(lines), title="All-Time Weak Spots", border_style="yellow"))
    else:
        console.print(
            Panel(
                "[dim]Weak-spot telemetry will populate as you complete new sessions.[/dim]",
                title="All-Time Weak Spots",
                border_style="dim",
            )
        )

    try:
        console.input("\n[dim]Press Enter to return to menu...[/dim]")
    except (KeyboardInterrupt, EOFError):
        pass
