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
    # Syntax colors for typed/illuminated code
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
        name="Dark+ Crisp",
        description="High-contrast VS Code Dark+ with punchy Monkeytype clarity",
        bg="#18181b",
        surface="#232329",
        accent="#569cd6",
        accent_rich="bright_cyan",
        success="#4ec9b0",
        warning="#e5c07b",
        error="#f44747",
        muted="#6b7280",
        text="#e4e4e7",
        typed_fg="#f4f4f5",
        untyped_fg="#636874",
        cursor_bg="#e5c07b",
        cursor_fg="#18181b",
        error_bg="#c53030",
        error_fg="#ffffff",
        auto_fg="#4ec9b0",
        line_num="#4b5563",
        line_num_current="#e5c07b",
        kw="#569cd6",
        func="#dcdcaa",
        cls="#4ec9b0",
        string="#ce9178",
        comment="#6a9955",
        operator="#d4d4d4",
        punctuation="#c8ccd4",
        name_color="#9cdcfe",
        number="#b5cea8",
        constant="#4fc1ff",
    ),
    "tokyo_night": ThemePalette(
        key="tokyo_night",
        name="Tokyo Night",
        description="Cool indigo dark palette with crisp cyan and amber highlights",
        bg="#1a1b26",
        surface="#24283b",
        accent="#7aa2f7",
        accent_rich="blue",
        success="#9ece6a",
        warning="#e0af68",
        error="#f7768e",
        muted="#565f89",
        text="#c0caf5",
        typed_fg="#c0caf5",
        untyped_fg="#565f89",
        cursor_bg="#7aa2f7",
        cursor_fg="#1a1b26",
        error_bg="#db4b4b",
        error_fg="#ffffff",
        auto_fg="#73daca",
        line_num="#414868",
        line_num_current="#7aa2f7",
        kw="#bb9af7",
        func="#7aa2f7",
        cls="#2ac3de",
        string="#9ece6a",
        comment="#565f89",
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
        muted="#616e88",
        text="#eceff4",
        typed_fg="#eceff4",
        untyped_fg="#616e88",
        cursor_bg="#88c0d0",
        cursor_fg="#242933",
        error_bg="#bf616a",
        error_fg="#eceff4",
        auto_fg="#8fbcbb",
        line_num="#4c566a",
        line_num_current="#88c0d0",
        kw="#81a1c1",
        func="#88c0d0",
        cls="#8fbcbb",
        string="#a3be8c",
        comment="#616e88",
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
        muted="#5c6370",
        text="#abb2bf",
        typed_fg="#dcdfe4",
        untyped_fg="#5c6370",
        cursor_bg="#e5c07b",
        cursor_fg="#1e2127",
        error_bg="#be5046",
        error_fg="#ffffff",
        auto_fg="#56b6c2",
        line_num="#4b5263",
        line_num_current="#e5c07b",
        kw="#c678dd",
        func="#61afef",
        cls="#e5c07b",
        string="#98c379",
        comment="#5c6370",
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
        surface="#1f1f1f",
        accent="#a1a1aa",
        accent_rich="white",
        success="#d4d4d8",
        warning="#a1a1aa",
        error="#ef4444",
        muted="#52525b",
        text="#e4e4e7",
        typed_fg="#f4f4f5",
        untyped_fg="#52525b",
        cursor_bg="#d4d4d8",
        cursor_fg="#141414",
        error_bg="#991b1b",
        error_fg="#ffffff",
        auto_fg="#71717a",
        line_num="#3f3f46",
        line_num_current="#d4d4d8",
        kw="#e4e4e7",
        func="#d4d4d8",
        cls="#d4d4d8",
        string="#a1a1aa",
        comment="#52525b",
        operator="#a1a1aa",
        punctuation="#a1a1aa",
        name_color="#e4e4e7",
        number="#d4d4d8",
        constant="#e4e4e7",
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
        "bar.success": f"bg:{theme.surface} {theme.success} bold",
        "bar.warning": f"bg:{theme.surface} {theme.warning} bold",
        "bar.error": f"bg:{theme.surface} {theme.error} bold",
        "progress.filled": f"bg:{theme.bg} {theme.accent}",
        "progress.empty": f"bg:{theme.bg} {theme.surface}",
        # Typing states
        # Typed text preserves vibrant syntax colors; untyped stays cleanly muted.
        "typing.correct": "bold",
        "typing.incorrect": f"bg:{theme.error_bg} {theme.error_fg} bold",
        "typing.cursor": f"bg:{theme.cursor_bg} {theme.cursor_fg} bold",
        "typing.cursor.incorrect": f"bg:{theme.error_bg} {theme.error_fg} bold underline",
        "typing.untyped": f"{theme.untyped_fg} nobold",
        "typing.auto": f"{theme.auto_fg} italic",
        # Syntax highlighting (active on typed text; overridden to muted on untyped)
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
    """Generate prompt_toolkit style dictionary for menus and previews."""
    return {
        "frame.bg": f"bg:{theme.bg}",
        "menu.header": f"bg:{theme.surface} {theme.accent} bold",
        "menu.subtitle": f"bg:{theme.surface} {theme.muted}",
        "menu.title": f"bold {theme.accent}",
        "menu.item": theme.text,
        "menu.item.dim": theme.muted,
        "menu.selected": f"bold {theme.cursor_fg} bg:{theme.accent}",
        "menu.badge.easy": theme.success,
        "menu.badge.medium": theme.warning,
        "menu.badge.hard": theme.error,
        "menu.filter": f"bg:{theme.surface} {theme.warning} bold",
        "menu.preview.title": f"bold {theme.accent}",
        "menu.preview.meta": theme.muted,
        "menu.preview.code": theme.text,
        "menu.border": theme.muted,
        "menu.instruction": f"bg:{theme.surface} {theme.muted}",
    }
