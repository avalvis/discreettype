from typing import List, Optional, Set, Tuple

from prompt_toolkit.application import Application
from prompt_toolkit.buffer import Buffer
from prompt_toolkit.document import Document
from prompt_toolkit.filters import Condition
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.keys import Keys
from prompt_toolkit.layout.containers import ConditionalContainer, HSplit, VSplit, Window
from prompt_toolkit.layout.controls import BufferControl, FormattedTextControl
from prompt_toolkit.layout.layout import Layout
from prompt_toolkit.layout.margins import NumberedMargin
from prompt_toolkit.lexers import PygmentsLexer
from prompt_toolkit.styles import Style
from pygments.lexers import get_lexer_by_name
from pygments.util import ClassNotFound

from ..config import ConfigManager
from ..core.analysis import format_language_name
from ..core.session import TypingSession
from .themes import DEFAULT_THEME_KEY, get_theme
from .typing import TypingStateProcessor, get_typing_style


# prompt_toolkit registers several default emacs bindings that interfere with
# a read-only buffer used for typing practice. We must explicitly reclaim them.
PAGER_KEYS_TO_RECLAIM = ("n", "N", "?", "/")

# Emacs cursor-movement bindings that operate on any buffer regardless of
# read-only status. Left unchecked they would let the user accidentally
# desynchronize the typing cursor from the typed text.
CTRL_NAV_KEYS_TO_DISABLE = (
    "c-a",
    "c-b",
    "c-e",
    "c-f",
    "c-left",
    "c-right",
    "c-home",
    "c-end",
    "c-up",
    "c-down",
)


def find_optional_whitespace_skip_target(
    template: str,
    start_pos: int,
    typed_char: str,
    case_insensitive: bool = False,
) -> Optional[int]:
    """Return the next matching index after contiguous spaces/tabs, if any."""
    if start_pos >= len(template) or typed_char in " \t\n":
        return None
    if template[start_pos] not in " \t":
        return None

    temp_pos = start_pos
    while temp_pos < len(template) and template[temp_pos] in " \t":
        temp_pos += 1

    if temp_pos < len(template):
        expected = template[temp_pos]
        if expected == typed_char or (case_insensitive and expected.lower() == typed_char.lower()):
            return temp_pos
    return None


def find_comment_skip_span(template: str, cursor_pos: int, language: str) -> Optional[Tuple[int, int]]:
    """Return (from_pos, to_pos) for a comment skip on the current line, if valid."""
    if cursor_pos < 0 or cursor_pos >= len(template):
        return None

    line_start = template.rfind("\n", 0, cursor_pos) + 1
    line_end = template.find("\n", cursor_pos)
    if line_end == -1:
        line_end = len(template)

    line = template[line_start:line_end]
    if not line:
        return None

    lang = language.lower()
    if lang in {"python", "bash"}:
        markers = ["#"]
    elif lang == "sql":
        markers = ["--"]
    else:
        markers = ["//", "#"]

    marker_rel_pos = -1
    marker_len = 0
    for marker in markers:
        pos = line.find(marker)
        if pos != -1 and (marker_rel_pos == -1 or pos < marker_rel_pos):
            marker_rel_pos = pos
            marker_len = len(marker)

    if marker_rel_pos == -1:
        return None

    comment_start = line_start + marker_rel_pos
    comment_end = line_end
    if comment_end <= comment_start:
        return None

    if cursor_pos < comment_start:
        between = template[cursor_pos:comment_start]
        if not all(ch in " \t" for ch in between):
            return None
        return (cursor_pos, comment_end)

    if comment_start <= cursor_pos < comment_end:
        return (cursor_pos, comment_end)

    if cursor_pos == comment_end and comment_start + marker_len < comment_end:
        return None

    return None


def compute_post_char_skip_cursor(
    template: str,
    cursor_pos: int,
    typed_char: str,
    auto_completed_indices: Set[int],
) -> int:
    """Compute safe post-typing cursor skips for IDE assist behavior."""
    if cursor_pos >= len(template):
        return cursor_pos

    # Allow repeated whitespace presses to glide through contiguous indentation.
    if typed_char in " \t":
        while cursor_pos < len(template) and template[cursor_pos] == typed_char:
            cursor_pos += 1
        return cursor_pos

    # Allow typed closer/quote to jump over auto-completed closers only.
    if typed_char in ")]}>\"'":
        while (
            cursor_pos < len(template)
            and cursor_pos in auto_completed_indices
            and template[cursor_pos] == typed_char
        ):
            cursor_pos += 1
        return cursor_pos

    return cursor_pos


def find_auto_completed_skip_target(
    cursor_pos: int,
    text_length: int,
    auto_completed_indices: Set[int],
) -> Optional[int]:
    """Return the cursor target when moving right over auto-completed indices."""
    if cursor_pos < 0 or cursor_pos >= text_length or cursor_pos not in auto_completed_indices:
        return None

    target = cursor_pos
    while target < text_length and target in auto_completed_indices:
        target += 1
    return target


def _build_boss_log_fragments(language: str) -> List[Tuple[str, str]]:
    """Return realistic muted developer build/test log output for Boss Mode."""
    lang = language.lower()
    if lang == "python":
        return [
            ("class:boss.dim", "  $ pytest -q --tb=short\n\n"),
            ("class:boss.text", "  collecting ... collected 48 items\n\n"),
            ("class:boss.ok", "  tests/core/test_pipeline.py ................          [ 33%]\n"),
            ("class:boss.ok", "  tests/core/test_serializer.py ..............          [ 62%]\n"),
            ("class:boss.ok", "  tests/api/test_handlers.py ..................         [100%]\n\n"),
            ("class:boss.ok", "  48 passed in 1.42s\n"),
            ("class:boss.dim", "  watching for file changes...\n"),
        ]
    if lang in {"typescript", "javascript"}:
        return [
            ("class:boss.dim", "  $ npm run typecheck && npm run build\n\n"),
            ("class:boss.text", "  > tsc --noEmit\n"),
            ("class:boss.ok", "  Found 0 errors.\n\n"),
            ("class:boss.text", "  > vite build --mode production\n"),
            ("class:boss.dim", "  dist/assets/index-8f41c2.js    142.8 kB | gzip: 44.1 kB\n"),
            ("class:boss.ok", "  ✓ built in 1.84s\n"),
        ]
    if lang == "rust":
        return [
            ("class:boss.dim", "  $ cargo check --workspace\n\n"),
            ("class:boss.text", "     Checking core-runtime v0.4.2\n"),
            ("class:boss.text", "     Checking net-codec v0.4.2\n"),
            ("class:boss.ok", "      Finished `dev` profile [unoptimized + debuginfo] target(s) in 0.91s\n"),
        ]
    if lang == "go":
        return [
            ("class:boss.dim", "  $ go test ./...\n\n"),
            ("class:boss.ok", "  ok      internal/service/cache      0.118s\n"),
            ("class:boss.ok", "  ok      internal/service/worker     0.241s\n"),
            ("class:boss.ok", "  ok      internal/transport/http     0.194s\n"),
        ]
    if lang == "sql":
        return [
            ("class:boss.dim", "  $ psql -f migrations/0042_indexes.sql\n\n"),
            ("class:boss.text", "  BEGIN\n"),
            ("class:boss.ok", "  CREATE INDEX CONCURRENTLY idx_orders_user_created\n"),
            ("class:boss.ok", "  ANALYZE public.orders;\n"),
            ("class:boss.ok", "  COMMIT  (0.312s)\n"),
        ]
    return [
        ("class:boss.dim", "  $ make check\n\n"),
        ("class:boss.text", "  [1/3] Compiling workspace targets...\n"),
        ("class:boss.text", "  [2/3] Running static analysis...\n"),
        ("class:boss.ok", "  [3/3] All checks passed (0 warnings).\n"),
    ]


class TypingApp:
    def __init__(
        self,
        snippet,
        mode: str = "standard",
        allow_refresh: bool = False,
        theme_key: Optional[str] = None,
        challenge: Optional[str] = None,
        time_limit_seconds: Optional[float] = None,
        pace_target_wpm: Optional[float] = None,
        restart_on_mistake: bool = False,
        sprint_chars_offset: int = 0,
        sprint_elapsed_offset: float = 0.0,
    ):
        self.snippet = snippet
        self.mode = mode
        self.allow_refresh = allow_refresh
        self.challenge = challenge
        self.time_limit_seconds = time_limit_seconds
        self.pace_target_wpm = pace_target_wpm
        self.restart_on_mistake = restart_on_mistake
        self.sprint_chars_offset = sprint_chars_offset
        self.sprint_elapsed_offset = sprint_elapsed_offset
        self._precision_resets = 0
        self._status_flash: str = ""

        if theme_key is None:
            try:
                theme_key = ConfigManager().load().theme
            except Exception:
                theme_key = DEFAULT_THEME_KEY
        self.theme_key = theme_key
        self.theme = get_theme(theme_key)

        self.session = TypingSession(snippet.id, snippet.code, snippet.language)
        self.boss_mode = False  # must be set before layout lambdas are evaluated

        self.template = snippet.code
        self.mistakes = {}  # Position -> Wrong Char
        self.auto_pairs = {}  # Opener Pos -> Closer Pos
        self.skipped_indices: Set[int] = set()
        self.comment_skip_history = []

        self.buffer = Buffer(
            document=Document(text=snippet.code, cursor_position=0),
            read_only=True,
            multiline=True,
        )

        self.kb = KeyBindings()
        self.setup_key_bindings()

        # Initialize Pygments lexer
        try:
            lexer = PygmentsLexer(get_lexer_by_name(snippet.language).__class__)
        except ClassNotFound:
            from pygments.lexers.python import PythonLexer
            lexer = PygmentsLexer(PythonLexer)
        self._lexer = lexer

        # Typing code pane with subtle left padding & line numbers
        self.typing_window = Window(
            content=BufferControl(
                buffer=self.buffer,
                lexer=lexer,
                input_processors=[TypingStateProcessor(self.mistakes, self.get_auto_completed_indices())],
                include_default_input_processors=False,
            ),
            left_margins=[NumberedMargin()],
            wrap_lines=False,
            allow_scroll_beyond_bottom=True,
            style="class:frame.bg",
        )

        self._boss_window = Window(
            content=FormattedTextControl(_build_boss_log_fragments(snippet.language)),
            style="class:frame.bg",
        )

        # Header bar (breadcrumb + challenge / streak indicator)
        self._normal_header_text = (
            f" {format_language_name(snippet.language)}  /  {snippet.title} "
        )
        self.header = Window(
            content=FormattedTextControl(self._get_header_fragments),
            height=1,
            style="class:bar.header",
        )

        # Thin Monkeytype-inspired progress bar directly under header
        self.progress_bar = Window(
            content=FormattedTextControl(self._get_progress_fragments),
            height=1,
            style="class:frame.bg",
        )

        # Live telemetry strip (WPM, Accuracy, Streak, Timer, Pace Delta)
        self.status_bar = Window(
            content=FormattedTextControl(self._get_status_fragments),
            height=1,
            style="class:bar.header",
        )

        # Footer keeps plain string `.text` for clean shortcut display & testability
        footer_parts = ["[F2] Restart"]
        if self.allow_refresh:
            footer_parts.append("[F5] Next Snippet")
        if self.mode == "ide":
            footer_parts.append("[→] Skip Comment/Closer")
        footer_parts.extend(["[F12] Boss Key", "[Ctrl+C] Exit"])
        footer_text = " " + "  |  ".join(footer_parts) + " "

        self.footer = Window(
            content=FormattedTextControl(footer_text),
            height=1,
            style="class:bar.muted",
        )

        _is_boss = Condition(lambda: self.boss_mode)

        editor_frame = VSplit([
            Window(width=2, style="class:frame.bg"),
            self.typing_window,
            Window(width=2, style="class:frame.bg"),
        ])

        self.layout = Layout(
            HSplit(
                [
                    self.header,
                    ConditionalContainer(self.progress_bar, filter=~_is_boss),
                    Window(height=1, style="class:frame.bg"),
                    ConditionalContainer(editor_frame, filter=~_is_boss),
                    ConditionalContainer(self._boss_window, filter=_is_boss),
                    Window(style="class:frame.bg"),
                    ConditionalContainer(self.status_bar, filter=~_is_boss),
                    self.footer,
                ],
                style="class:frame.bg",
            ),
            focused_element=self.typing_window,
        )

        self.app = Application(
            layout=self.layout,
            key_bindings=self.kb,
            style=Style.from_dict(get_typing_style(self.theme_key)),
            full_screen=True,
            refresh_interval=0.25,
        )

    def _remaining_time(self) -> Optional[float]:
        if self.time_limit_seconds is None:
            return None
        elapsed = self.sprint_elapsed_offset + self.session.duration
        return max(0.0, self.time_limit_seconds - elapsed)

    def _get_header_fragments(self) -> List[Tuple[str, str]]:
        if self.boss_mode:
            return [("class:bar.accent", " [build] "), ("class:bar.header", "Running workspace checks...")]

        lang_label = format_language_name(self.snippet.language)
        mode_label = "IDE" if self.mode == "ide" else "STRICT"
        diff_label = getattr(self.snippet, "difficulty", "medium").upper()
        frags: List[Tuple[str, str]] = [
            ("class:bar.accent", f" {lang_label} "),
            ("class:bar.muted", " / "),
            ("class:bar.header", f"{self.snippet.title} "),
            ("class:bar.muted", f" [{diff_label} · {mode_label}]"),
        ]

        if self.challenge == "sprint":
            rem = self._remaining_time()
            if rem is not None:
                style = "class:bar.error" if rem <= 10 else "class:bar.warning"
                frags.append(("class:bar.muted", "   "))
                frags.append((style, f"SPRINT {rem:04.1f}s"))
                if rem <= 0 and self.session.end_time is None and self.session.start_time is not None:
                    self._finish_sprint_timeout()
        elif self.challenge == "precision":
            tag = "ZERO-ERROR" if self.restart_on_mistake else "PRECISION"
            frags.append(("class:bar.muted", "   "))
            frags.append(("class:bar.warning", tag))
            if self._precision_resets:
                frags.append(("class:bar.muted", f" (reset #{self._precision_resets})"))
        elif self.challenge == "pace" and self.pace_target_wpm:
            frags.append(("class:bar.muted", "   "))
            frags.append(("class:bar.accent", f"PACE TARGET {self.pace_target_wpm:.0f} WPM"))
        elif self.challenge == "weak_spot":
            frags.append(("class:bar.muted", "   "))
            frags.append(("class:bar.accent", "WEAK-SPOT DRILL"))

        return frags

    def _get_progress_fragments(self) -> List[Tuple[str, str]]:
        total = max(len(self.template), 1)
        pos = min(self.buffer.cursor_position, total)
        ratio = pos / total
        bar_width = 44
        filled = int(round(ratio * bar_width))
        pct = int(ratio * 100)
        return [
            ("class:frame.bg", "  "),
            ("class:progress.filled", "━" * filled),
            ("class:progress.empty", "─" * (bar_width - filled)),
            ("class:bar.muted", f"  {pct:3d}%"),
        ]

    def _get_status_fragments(self) -> List[Tuple[str, str]]:
        pos = self.buffer.cursor_position
        total_chars = self.sprint_chars_offset + pos
        total_elapsed = self.sprint_elapsed_offset + self.session.duration

        if total_elapsed > 0.25 and total_chars > 0:
            wpm = (total_chars / 5.0) / (total_elapsed / 60.0)
        else:
            wpm = 0.0

        acc = self.session.live_accuracy(pos)
        acc_style = (
            "class:bar.success" if acc >= 97.0
            else "class:bar.warning" if acc >= 92.0
            else "class:bar.error"
        )

        frags: List[Tuple[str, str]] = [
            ("class:bar.muted", " WPM "),
            ("class:bar.accent", f"{wpm:5.1f}"),
            ("class:bar.muted", "   ACC "),
            (acc_style, f"{acc:5.1f}%"),
            ("class:bar.muted", "   TIME "),
            ("class:bar.header", f"{total_elapsed:5.1f}s"),
        ]

        if self.session.errors:
            frags.extend([
                ("class:bar.muted", "   ERR "),
                ("class:bar.error", f"{self.session.errors}"),
            ])

        if self.session.current_streak >= 5:
            streak_style = "class:bar.success" if self.session.current_streak >= 20 else "class:bar.warning"
            frags.extend([
                ("class:bar.muted", "   STREAK "),
                (streak_style, f"{self.session.current_streak}"),
            ])

        if self.pace_target_wpm and wpm > 0:
            delta = wpm - self.pace_target_wpm
            delta_style = "class:bar.success" if delta >= 0 else "class:bar.error"
            sign = "+" if delta >= 0 else ""
            frags.extend([
                ("class:bar.muted", "   PACE "),
                (delta_style, f"{sign}{delta:.1f}"),
            ])

        if self._status_flash:
            frags.extend([
                ("class:bar.muted", "   "),
                ("class:bar.warning", self._status_flash),
            ])

        return frags

    def get_auto_completed_indices(self) -> Set[int]:
        """Return a set of all indices that were automatically handled."""
        return set(self.auto_pairs.values()) | self.skipped_indices

    def reset_session(self, flash_message: str = "") -> None:
        """Reset cursor, session metrics, and assists cleanly in-place."""
        self.session = TypingSession(self.snippet.id, self.snippet.code, self.snippet.language)
        self.mistakes.clear()
        self.auto_pairs.clear()
        self.skipped_indices.clear()
        self.comment_skip_history.clear()
        self.buffer.set_document(Document(text=self.template, cursor_position=0), bypass_readonly=True)
        self._status_flash = flash_message
        self.update_ui_processors()
        if hasattr(self, "app") and hasattr(self.app, "invalidate"):
            self.app.invalidate()

    def setup_key_bindings(self) -> None:
        @self.kb.add("c-c")
        def _(event):
            event.app.exit()

        @self.kb.add("f12")
        def _(event):
            self.toggle_boss_mode()

        @self.kb.add("f2")
        def _(event):
            if not self.boss_mode:
                self.reset_session(flash_message="Restarted")

        if self.allow_refresh:
            @self.kb.add("f5")
            def _(event):
                if not self.boss_mode:
                    event.app.exit(result="refresh_snippet")

        @self.kb.add("backspace")
        def _(event):
            if self.boss_mode:
                return
            cur = self.buffer.cursor_position
            # Clear mistake on the current position before stepping back
            if cur in self.mistakes:
                del self.mistakes[cur]
                return

            if cur > 0:
                self.buffer.cursor_position -= 1
                pos = self.buffer.cursor_position
                self.mistakes.pop(pos, None)

                # IDE Mode: If we backspace an opener, also un-auto-complete its closer
                if self.mode == "ide" and pos in self.auto_pairs:
                    del self.auto_pairs[pos]
                    self.update_ui_processors()

                # IDE Mode: If we backspace over skipped whitespace, restore it.
                if self.mode == "ide" and pos in self.skipped_indices:
                    self.skipped_indices.remove(pos)
                    self.update_ui_processors()

        @self.kb.add("enter")
        def _(event):
            self.handle_char("\n")

        # Disable navigation keys that could desync the typing cursor
        @self.kb.add("up")
        @self.kb.add("down")
        @self.kb.add("pageup")
        @self.kb.add("pagedown")
        @self.kb.add("home")
        @self.kb.add("end")
        def _(event):
            pass

        @self.kb.add("right")
        def _(event):
            if self.boss_mode or self.mode != "ide":
                return

            auto_target = find_auto_completed_skip_target(
                self.buffer.cursor_position,
                len(self.template),
                self.get_auto_completed_indices(),
            )
            if auto_target is not None:
                self.buffer.cursor_position = auto_target
                self._check_completion()
                return

            span = find_comment_skip_span(self.template, self.buffer.cursor_position, self.snippet.language)
            if not span:
                return
            from_pos, to_pos = span
            newly_skipped = set()
            for i in range(from_pos, to_pos):
                if i not in self.skipped_indices:
                    newly_skipped.add(i)
                self.skipped_indices.add(i)
            self.comment_skip_history.append((from_pos, to_pos, newly_skipped))
            self.buffer.cursor_position = to_pos
            self.update_ui_processors()
            self._check_completion()

        @self.kb.add("left")
        def _(event):
            if self.boss_mode or self.mode != "ide" or not self.comment_skip_history:
                return
            from_pos, to_pos, newly_skipped = self.comment_skip_history[-1]
            if self.buffer.cursor_position != to_pos:
                return
            self.comment_skip_history.pop()
            for i in newly_skipped:
                self.skipped_indices.discard(i)
            self.buffer.cursor_position = from_pos
            self.update_ui_processors()

        @self.kb.add("tab")
        def _(event):
            if self.boss_mode:
                return
            pos = self.buffer.cursor_position
            if pos < len(self.template):
                # 1. Skip indentation
                if self.template[pos] in " \t":
                    if self.mode == "ide":
                        while (
                            self.buffer.cursor_position < len(self.template)
                            and self.template[self.buffer.cursor_position] in " \t"
                        ):
                            self.handle_char(self.template[self.buffer.cursor_position])
                    else:
                        target = self.template[pos : pos + 4]
                        if target == "    ":
                            for _ in range(4):
                                self.handle_char(" ")
                        elif self.template[pos] == "\t":
                            self.handle_char("\t")
                        elif self.template[pos] == " ":
                            self.handle_char(" ")
                # 2. IDE Mode: Skip auto-completed closers
                elif self.mode == "ide" and pos in self.get_auto_completed_indices():
                    while (
                        self.buffer.cursor_position < len(self.template)
                        and self.buffer.cursor_position in self.get_auto_completed_indices()
                    ):
                        self.buffer.cursor_position += 1
                    self._check_completion()

        for pager_key in PAGER_KEYS_TO_RECLAIM:
            @self.kb.add(pager_key)
            def _(event):
                self.handle_char(event.data)

        for ctrl_key in CTRL_NAV_KEYS_TO_DISABLE:
            @self.kb.add(ctrl_key)
            def _(event):
                pass

        @self.kb.add(Keys.BracketedPaste)
        def _(event):
            pass

        @self.kb.add("<any>")
        def _(event):
            for char in event.data:
                if not char.isprintable():
                    continue
                self.handle_char(char)

    def handle_char(self, char: str) -> None:
        if self.boss_mode:
            return
        if not self.template:
            self._check_completion()
            return
        if not self.session.start_time:
            self.session.start()
        self._status_flash = ""

        # Timed sprint cutoff check
        rem = self._remaining_time()
        if rem is not None and rem <= 0:
            self._finish_sprint_timeout()
            return

        is_sql = self.snippet.language.lower() == "sql"

        # IDE Mode: Flexible Whitespace (ignore stray space when target isn't whitespace)
        if self.mode == "ide":
            if char in " \t" and self.buffer.cursor_position < len(self.template):
                if self.template[self.buffer.cursor_position] not in " \t":
                    return

        pos = self.buffer.cursor_position
        if pos >= len(self.template):
            self._check_completion()
            return

        target_char = self.template[pos]
        is_correct = char == target_char
        if not is_correct and self.mode == "ide" and is_sql:
            if char.lower() == target_char.lower():
                is_correct = True

        # IDE Mode: Allow skipping indentation-like whitespace naturally
        if self.mode == "ide" and not is_correct:
            skip_target = find_optional_whitespace_skip_target(
                self.template,
                pos,
                char,
                case_insensitive=is_sql,
            )
            if skip_target is not None:
                for i in range(pos, skip_target):
                    self.skipped_indices.add(i)
                self.buffer.cursor_position = skip_target
                pos = skip_target
                target_char = self.template[pos]
                is_correct = True
                self.update_ui_processors()

        self.session.record_keystroke(pos, target_char, char, is_correct)

        if is_correct:
            self.mistakes.pop(pos, None)
            self.buffer.cursor_position += 1
        else:
            if self.restart_on_mistake:
                self._precision_resets += 1
                self.reset_session(flash_message=f"Reset on mistake (attempt #{self._precision_resets + 1})")
                return
            self.mistakes[pos] = char

        # IDE Mode Assists — only run after an accepted keystroke!
        if self.mode == "ide" and is_correct:
            # 1. Newline Indentation Assist
            if char == "\n":
                new_pos = self.buffer.cursor_position
                while new_pos < len(self.template) and self.template[new_pos] in " \t":
                    self.skipped_indices.add(new_pos)
                    new_pos += 1
                self.buffer.cursor_position = new_pos
                self.update_ui_processors()

            # 2. Smart Auto-Pairing
            elif char in "([{<'\"":
                opener_pos = pos
                closer_pos = self.find_matching_closer(opener_pos, char)
                if closer_pos != -1:
                    self.auto_pairs[opener_pos] = closer_pos
                    self.update_ui_processors()

            # 3. Safe post-char skips for whitespace/auto-completed closers
            self.buffer.cursor_position = compute_post_char_skip_cursor(
                self.template,
                self.buffer.cursor_position,
                char,
                self.get_auto_completed_indices(),
            )

        self._check_completion()

    def find_matching_closer(self, opener_pos: int, opener_char: str) -> int:
        pairs = {"(": ")", "[": "]", "{": "}", "<": ">", "'": "'", "\"": "\""}
        closer_char = pairs.get(opener_char)
        if not closer_char:
            return -1

        if opener_char in "'\"":
            # Never treat an already auto-completed closer as a new opener
            if opener_pos in self.get_auto_completed_indices():
                return -1

            # Determine if this quote is closing an open quote on the same line
            line_start = self.template.rfind("\n", 0, opener_pos) + 1
            prior_unescaped = 0
            i = line_start
            while i < opener_pos:
                if self.template[i] == "\\" and i + 1 < opener_pos:
                    i += 2
                    continue
                if self.template[i] == opener_char:
                    prior_unescaped += 1
                i += 1
            if prior_unescaped % 2 == 1:
                return -1

            # Find matching closing quote on the same line
            i = opener_pos + 1
            while i < len(self.template):
                if self.template[i] == "\n":
                    break
                if self.template[i] == "\\" and i + 1 < len(self.template):
                    i += 2
                    continue
                if self.template[i] == closer_char:
                    return i
                i += 1
            return -1

        if opener_char == "<":
            # Only pair `<` when it looks like a generic/template/include delimiter,
            # NOT a comparison operator such as `x < 10` or `a <= b`.
            if opener_pos + 1 >= len(self.template):
                return -1
            next_ch = self.template[opener_pos + 1]
            if next_ch in " \t\n=<":
                return -1
            stack = 1
            for i in range(opener_pos + 1, len(self.template)):
                ch = self.template[i]
                if ch in "\n;":
                    return -1
                if ch == "<":
                    stack += 1
                elif ch == ">":
                    stack -= 1
                    if stack == 0:
                        return i
            return -1

        stack = 1
        for i in range(opener_pos + 1, len(self.template)):
            if self.template[i] == opener_char:
                stack += 1
            elif self.template[i] == closer_char:
                stack -= 1
                if stack == 0:
                    return i
        return -1

    def _finish_sprint_timeout(self) -> None:
        """Finish immediately when Timed Sprint countdown hits zero."""
        if self.session.end_time is None:
            self.session.end()
            result = self.session.get_metrics(
                chars_completed=self.buffer.cursor_position,
                mode=self.mode,
                challenge=self.challenge,
            )
            self.app.exit(result=("sprint_timeout", result))

    def _check_completion(self) -> None:
        """Trigger session end when cursor has reached or passed the end of the template."""
        if self.buffer.cursor_position >= len(self.template) and self.session.end_time is None:
            self.session.end()
            result = self.session.get_metrics(
                mode=self.mode,
                challenge=self.challenge,
            )
            self.app.exit(result=result)

    def update_ui_processors(self) -> None:
        if hasattr(self, "typing_window"):
            control = self.typing_window.content
            if isinstance(control, BufferControl):
                for p in control.input_processors:
                    if isinstance(p, TypingStateProcessor):
                        p.auto_completed = self.get_auto_completed_indices()
                        break

    def toggle_boss_mode(self) -> None:
        self.boss_mode = not self.boss_mode
        if self.boss_mode:
            self.session.pause()
        else:
            self.session.resume()
        if hasattr(self, "app") and hasattr(self.app, "invalidate"):
            self.app.invalidate()

    def run(self):
        return self.app.run()
