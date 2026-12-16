from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class ThemePalette:
    """Coordinated color palette for both prompt_toolkit and Rich views."""

    key: str
    name: str
    description: str
    bg: str
    surface: str
    accent: str
    accent_rich: str
    success: str
    warning: str
    error: str
    muted: str
    text: str
    typed_fg: str
    untyped_fg: str
    cursor_bg: str
    cursor_fg: str
    error_bg: str
    error_fg: str
    auto_fg: str
    line_num: str
    line_num_current: str
    # Syntax colors
    kw: str
    func: str
    cls: str
    string: str
    comment: str
    operator: str
    punctuation: str
    name_color: str
    number: str
    constant: str


THEMES: Dict[str, ThemePalette] = {
    "dark_plus": ThemePalette(
        key="dark_plus",
        name="Dark+ (Default)",
        description="Classic VS Code Dark+ syntax colors on clean dark background",
        bg="#1e1e1e",
        surface="#2a2a2e",
        accent="#569cd6",
        accent_rich="bright_cyan",
        success="#4ec9b0",
        warning="#e5c07b",
        error="#f44747",
        muted="#858585",
        text="#d4d4d4",
        typed_fg="#ffffff",
        untyped_fg="#858585",
        cursor_bg="#4a4a52",
        cursor_fg="#ffffff",
        error_bg="#cc3333",
        error_fg="#ffffff",
        auto_fg="#4ec9b0",
        line_num="#5a5a5a",
        line_num_current="#c6c6c6",
        kw="#569cd6",
        func="#dcdcaa",
        cls="#4ec9b0",
        string="#ce9178",
        comment="#6a9955",
        operator="#d4d4d4",
        punctuation="#cccccc",
        name_color="#9cdcfe",
        number="#b5cea8",
        constant="#4fc1ff",
    ),
    "tokyo_night": ThemePalette(
        key="tokyo_night",
        name="Tokyo Night",
        description="Cool indigo dark palette with crisp blue and green syntax",
        bg="#1a1b26",
        surface="#24283b",
        accent="#7aa2f7",
        accent_rich="blue",
        success="#9ece6a",
        warning="#e0af68",
        error="#f7768e",
        muted="#7982a9",
        text="#c0caf5",
        typed_fg="#ffffff",
        untyped_fg="#565f89",
        cursor_bg="#3b4261",
        cursor_fg="#ffffff",
        error_bg="#db4b4b",
        error_fg="#ffffff",
        auto_fg="#73daca",
        line_num="#414868",
        line_num_current="#7aa2f7",
        kw="#bb9af7",
        func="#7aa2f7",
        cls="#2ac3de",
        string="#9ece6a",
        comment="#6b749e",
        operator="#89ddff",
        punctuation="#a9b1d6",
        name_color="#c0caf5",
        number="#ff9e64",
        constant="#ff9e64",
    ),
    "nord": ThemePalette(
        key="nord",
        name="Nord Slate",
        description="Subdued arctic blues and frost tones for low-glare focus",
        bg="#242933",
        surface="#2e3440",
        accent="#88c0d0",
        accent_rich="cyan",
        success="#a3be8c",
        warning="#ebcb8b",
        error="#bf616a",
        muted="#7b88a1",
        text="#eceff4",
        typed_fg="#ffffff",
        untyped_fg="#616e88",
        cursor_bg="#434c5e",
        cursor_fg="#ffffff",
        error_bg="#bf616a",
        error_fg="#eceff4",
        auto_fg="#8fbcbb",
        line_num="#4c566a",
        line_num_current="#88c0d0",
        kw="#81a1c1",
        func="#88c0d0",
        cls="#8fbcbb",
        string="#a3be8c",
        comment="#7b88a1",
        operator="#81a1c1",
        punctuation="#d8dee9",
        name_color="#d8dee9",
        number="#b48ead",
        constant="#d08770",
    ),
    "one_dark": ThemePalette(
        key="one_dark",
        name="One Dark Pro",
        description="Balanced charcoal background with warm, readable accents",
        bg="#1e2127",
        surface="#282c34",
        accent="#61afef",
        accent_rich="bright_blue",
        success="#98c379",
        warning="#e5c07b",
        error="#e06c75",
        muted="#7f848e",
        text="#abb2bf",
        typed_fg="#ffffff",
        untyped_fg="#5c6370",
        cursor_bg="#3e4451",
        cursor_fg="#ffffff",
        error_bg="#be5046",
        error_fg="#ffffff",
        auto_fg="#56b6c2",
        line_num="#4b5263",
        line_num_current="#e5c07b",
        kw="#c678dd",
        func="#61afef",
        cls="#e5c07b",
        string="#98c379",
        comment="#7f848e",
        operator="#56b6c2",
        punctuation="#abb2bf",
        name_color="#e06c75",
        number="#d19a66",
        constant="#d19a66",
    ),
    "stealth": ThemePalette(
        key="stealth",
        name="Stealth Monochrome",
        description="Ultra-discreet grayscale terminal aesthetic for high-visibility desks",
        bg="#141414",
        surface="#242424",
        accent="#a1a1aa",
        accent_rich="white",
        success="#d4d4d8",
        warning="#a1a1aa",
        error="#ef4444",
        muted="#71717a",
        text="#d4d4d8",
        typed_fg="#ffffff",
        untyped_fg="#71717a",
        cursor_bg="#3f3f46",
        cursor_fg="#ffffff",
        error_bg="#991b1b",
        error_fg="#ffffff",
        auto_fg="#a1a1aa",
        line_num="#52525b",
        line_num_current="#d4d4d8",
        kw="#d4d4d8",
        func="#a1a1aa",
        cls="#d4d4d8",
        string="#a1a1aa",
        comment="#71717a",
        operator="#a1a1aa",
        punctuation="#a1a1aa",
        name_color="#d4d4d8",
        number="#a1a1aa",
        constant="#d4d4d8",
    ),
}

DEFAULT_THEME_KEY = "dark_plus"


def get_theme(theme_key: str) -> ThemePalette:
    return THEMES.get(theme_key, THEMES[DEFAULT_THEME_KEY])


def list_themes() -> List[ThemePalette]:
    return list(THEMES.values())


def build_typing_style_dict(theme: ThemePalette) -> Dict[str, str]:
    """Generate prompt_toolkit style dictionary for the typing session view."""
    return {
        # Base frame & bars
        "frame.bg": f"bg:{theme.bg}",
        "bar.header": f"bg:{theme.surface} {theme.text}",
        "bar.accent": f"bg:{theme.surface} {theme.accent} bold",
        "bar.muted": f"bg:{theme.surface} {theme.muted}",
        "bar.footer": f"bg:{theme.surface} {theme.text}",
        "bar.success": f"bg:{theme.surface} {theme.success} bold",
        "bar.warning": f"bg:{theme.surface} {theme.warning} bold",
        "bar.error": f"bg:{theme.surface} {theme.error} bold",
        "progress.filled": f"bg:{theme.bg} {theme.accent}",
        "progress.empty": f"bg:{theme.bg} {theme.line_num}",
        "progress.pct": f"bg:{theme.bg} {theme.muted}",
        # Typing states:
        # - Untyped keeps full crisp syntax highlighting
        # - Typed shifts cleanly to bright bold white for instant progress clarity
        # - Mistakes flash immediately in red on the cursor position
        "typing.correct": f"bold {theme.typed_fg}",
        "typing.incorrect": f"bg:{theme.error_bg} {theme.error_fg} bold",
        "typing.cursor": f"bg:{theme.cursor_bg} {theme.cursor_fg} bold",
        "typing.cursor.incorrect": f"bg:{theme.error_bg} {theme.error_fg} bold",
        "typing.untyped": "",
        "typing.auto": f"{theme.auto_fg}",
        # IDE Syntax Colors
        "pygments.keyword": f"{theme.kw} bold",
        "pygments.keyword.declaration": f"{theme.kw} bold",
        "pygments.keyword.pseudo": theme.kw,
        "pygments.name.function": theme.func,
        "pygments.name.class": theme.cls,
        "pygments.name.builtin": theme.kw,
        "pygments.name.variable": theme.name_color,
        "pygments.name.constant": theme.constant,
        "pygments.name": theme.name_color,
        "pygments.string": theme.string,
        "pygments.comment": f"{theme.comment} italic",
        "pygments.operator": theme.operator,
        "pygments.punctuation": theme.punctuation,
        "pygments.literal.number": theme.number,
        # Gutter
        "line-number": f"bg:{theme.bg} {theme.line_num}",
        "line-number.current": f"bg:{theme.bg} {theme.line_num_current} bold",
        # Boss mode log
        "boss.dim": f"bg:{theme.bg} {theme.muted}",
        "boss.ok": f"bg:{theme.bg} {theme.success}",
        "boss.text": f"bg:{theme.bg} {theme.text}",
    }


def build_menu_style_dict(theme: ThemePalette) -> Dict[str, str]:
    """Clean, terminal-native selector styling.

    Uses the `sel.*` class prefix intentionally — `prompt_toolkit`'s built-in
    WIDGETS_STYLE defines `menu` with `bg:#888888`, so using `menu.*` would
    paint an unintended bright-gray highlight behind every line.
    """
    return {
        "sel.title": f"bold {theme.accent}",
        "sel.subtitle": theme.muted,
        "sel.item": "#cccccc",
        "sel.item.dim": theme.muted,
        "sel.pointer": f"bold {theme.accent} bg:#2e2e32",
        "sel.selected": "bold #ffffff bg:#2e2e32",
        "sel.badge.easy": theme.success,
        "sel.badge.medium": theme.warning,
        "sel.badge.hard": theme.error,
        "sel.filter": f"bold {theme.warning}",
        "sel.preview.title": f"bold {theme.accent}",
        "sel.preview.meta": theme.muted,
        "sel.preview.code": "#cccccc",
        "sel.border": "#444444",
        "sel.instruction": f"italic {theme.comment}",
    }
