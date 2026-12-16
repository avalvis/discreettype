import time
from types import SimpleNamespace

from prompt_toolkit.buffer import Buffer
from prompt_toolkit.document import Document
from prompt_toolkit.layout.controls import BufferControl
from prompt_toolkit.layout.processors import TransformationInput

from typing_tool.storage.models import Snippet
from typing_tool.ui.app import TypingApp, find_optional_whitespace_skip_target
from typing_tool.ui.menu import InteractiveSelector
from typing_tool.ui.typing import TypingStateProcessor


class _DummyApp:
    def __init__(self, *args, **kwargs):
        self.exited_with = None
        self.invalidated = 0

    def exit(self, result=None):
        self.exited_with = result

    def invalidate(self):
        self.invalidated += 1

    def run(self):
        return None


def _make_app(monkeypatch, code: str, language: str = "python", mode: str = "ide", **kwargs) -> TypingApp:
    monkeypatch.setattr("typing_tool.ui.app.Application", _DummyApp)
    snippet = Snippet(id="test-1", language=language, title="test", code=code, difficulty="easy", tags=[])
    return TypingApp(snippet, mode=mode, **kwargs)


def test_mistake_renders_in_red_at_cursor_and_dimmed_untyped():
    buf = Buffer(document=Document(text="abc\ndef", cursor_position=1), read_only=True)
    control = BufferControl(buffer=buf)
    proc = TypingStateProcessor(mistakes={1: "x"}, auto_completed={2})

    ti = TransformationInput(
        buffer_control=control,
        document=buf.document,
        lineno=0,
        source_to_display=lambda i: i,
        fragments=[("class:pygments.name", "abc")],
        width=80,
        height=10,
    )
    out = proc.apply_transformation(ti).fragments

    # index 0 (< cursor): illuminated syntax + correct
    assert "class:typing.correct" in out[0][0]
    assert out[0][1] == "a"
    # index 1 (== cursor, mistake!): red cursor style showing typed wrong char
    assert out[1] == ("class:typing.cursor.incorrect", "x")
    # index 2 (auto_completed ahead of cursor)
    assert out[2] == ("class:typing.auto", "c")


def test_mistake_on_space_and_newline_uses_visible_glyph():
    buf = Buffer(document=Document(text="a b\nc", cursor_position=3), read_only=True)
    control = BufferControl(buffer=buf)
    proc = TypingStateProcessor(mistakes={3: " "}, auto_completed=set())

    ti = TransformationInput(
        buffer_control=control,
        document=buf.document,
        lineno=0,
        source_to_display=lambda i: i,
        fragments=[("", "a b")],
        width=80,
        height=10,
    )
    out = proc.apply_transformation(ti).fragments
    # At index 3 (newline at end of line 0), mistake space renders as visible dot with error style
    assert out[-1] == ("class:typing.cursor.incorrect", "·")


def test_wrong_enter_does_not_skip_spaces_in_ide_mode(monkeypatch):
    app = _make_app(monkeypatch, "a    b", mode="ide")
    # Press Enter on 'a' (wrong key!) -> must not jump over spaces
    app.handle_char("\n")
    assert app.buffer.cursor_position == 0
    assert app.session.errors == 1
    assert app.mistakes[0] == "\n"


def test_angle_bracket_not_paired_for_comparisons_but_paired_for_generics(monkeypatch):
    cmp_app = _make_app(monkeypatch, "if x < 10:\n    return y > 0", language="python", mode="ide")
    lt_pos = cmp_app.template.index("<")
    assert cmp_app.find_matching_closer(lt_pos, "<") == -1

    gen_app = _make_app(monkeypatch, "Vec<String>", language="rust", mode="ide")
    lt_pos = gen_app.template.index("<")
    assert gen_app.find_matching_closer(lt_pos, "<") == gen_app.template.index(">")


def test_closing_quote_does_not_pair_with_next_string(monkeypatch):
    app = _make_app(monkeypatch, 'print("a", "b")', language="python", mode="ide")
    first_open = app.template.index('"')
    first_close = app.template.index('"', first_open + 1)
    second_open = app.template.index('"', first_close + 1)
    second_close = app.template.index('"', second_open + 1)

    assert app.find_matching_closer(first_open, '"') == first_close
    # Closing quote of "a" must NOT pair with opening quote of "b"
    assert app.find_matching_closer(first_close, '"') == -1
    assert app.find_matching_closer(second_open, '"') == second_close


def test_sql_case_insensitive_whitespace_skip():
    target = find_optional_whitespace_skip_target("    SELECT", 0, "s", case_insensitive=True)
    assert target == 4
    assert find_optional_whitespace_skip_target("    SELECT", 0, "s", case_insensitive=False) is None


def test_boss_mode_pauses_session_timer(monkeypatch):
    app = _make_app(monkeypatch, "abc", mode="standard")
    app.handle_char("a")
    time.sleep(0.03)
    app.toggle_boss_mode()
    paused_duration = app.session.duration
    time.sleep(0.05)
    assert abs(app.session.duration - paused_duration) < 0.005

    app.toggle_boss_mode()
    time.sleep(0.03)
    assert app.session.duration > paused_duration


def test_precision_mode_resets_on_mistake(monkeypatch):
    app = _make_app(monkeypatch, "abc", mode="standard", challenge="precision", restart_on_mistake=True)
    app.handle_char("a")
    assert app.buffer.cursor_position == 1
    app.handle_char("z")  # mistake -> auto reset
    assert app.buffer.cursor_position == 0
    assert app._precision_resets == 1
    assert app.session.errors == 0


def test_menu_empty_list_and_instruction_token_style():
    empty_sel = InteractiveSelector("Empty", [], full_screen=False)
    assert empty_sel.run() is None
    empty_sel._move(1)
    assert empty_sel.index == 0

    sel = InteractiveSelector("Test", ["Alpha", "Beta"], full_screen=False, searchable=True)
    tokens = sel.get_tokens()
    for style, text in tokens:
        assert "\n" not in style
        # Selected highlight must never include trailing newline (prevents highlight bleeding)
        if style == "class:sel.selected":
            assert "\n" not in text

    sel.filter_text = "bet"
    assert sel._filtered_entries() == [("Beta", "Beta")]


def test_selector_styles_do_not_collide_with_prompt_toolkit_defaults():
    from prompt_toolkit.styles import Style, default_ui_style, merge_styles
    from typing_tool.ui.themes import build_menu_style_dict, get_theme

    raw = build_menu_style_dict(get_theme("dark_plus"))
    merged = merge_styles([default_ui_style(), Style.from_dict(raw)])
    for cls_name, definition in raw.items():
        attrs = merged.get_attrs_for_style_str(f"class:{cls_name}")
        if "bg:" not in definition:
            assert not attrs.bgcolor, f"{cls_name} inherited unexpected bgcolor={attrs.bgcolor!r}"


def test_untyped_code_preserves_syntax_highlighting():
    buf = Buffer(document=Document(text="def f():", cursor_position=0), read_only=True)
    control = BufferControl(buffer=buf)
    proc = TypingStateProcessor(mistakes={}, auto_completed=set())

    ti = TransformationInput(
        buffer_control=control,
        document=buf.document,
        lineno=0,
        source_to_display=lambda i: i,
        fragments=[("class:pygments.keyword", "def")],
        width=80,
        height=10,
    )
    out = proc.apply_transformation(ti).fragments
    # Untyped characters after cursor keep their pygments syntax class
    assert "class:pygments.keyword" in out[1][0]
    assert "class:pygments.keyword" in out[2][0]


def test_footer_fits_80_columns_with_f5_enabled(monkeypatch):
    app = _make_app(monkeypatch, "x = 1", mode="ide", allow_refresh=True)
    footer_text = app.footer.content.text
    assert "[F5] Next Snippet" in footer_text
    assert len(footer_text) <= 80
