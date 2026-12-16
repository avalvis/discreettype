from typing import Any, Callable, List, Optional, Tuple

from prompt_toolkit.application import Application
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.layout.containers import HSplit, VSplit, Window
from prompt_toolkit.layout.controls import FormattedTextControl
from prompt_toolkit.layout.dimension import Dimension
from prompt_toolkit.layout.layout import Layout
from prompt_toolkit.styles import Style

from ..config import ConfigManager
from .themes import DEFAULT_THEME_KEY, build_menu_style_dict, get_theme


PreviewFn = Callable[[Any], List[Tuple[str, str]]]


class InteractiveSelector:
    """
    Modern, keyboard-navigable selection menu with optional live filtering
    and split-pane item preview.
    """

    def __init__(
        self,
        title: str,
        items: List[Any],
        labels: Optional[List[str]] = None,
        full_screen: bool = True,
        erase_when_done: bool = True,
        subtitle: Optional[str] = None,
        searchable: bool = False,
        preview_fn: Optional[PreviewFn] = None,
        theme_key: Optional[str] = None,
    ):
        self.title = title
        self.all_items = list(items)
        self.all_labels = list(labels) if labels is not None else [str(i) for i in items]
        self.full_screen = full_screen
        self.erase_when_done = erase_when_done
        self.subtitle = subtitle
        self.searchable = searchable
        self.preview_fn = preview_fn

        if theme_key is None:
            try:
                theme_key = ConfigManager().load().theme
            except Exception:
                theme_key = DEFAULT_THEME_KEY
        self.theme = get_theme(theme_key)

        self.filter_text = ""
        self.filtering = False
        self.index = 0
        self.result = None

        self.kb = KeyBindings()
        self.setup_key_bindings()
        self.style = Style.from_dict(build_menu_style_dict(self.theme))

    def _filtered_entries(self) -> List[Tuple[Any, str]]:
        if not self.filter_text:
            return list(zip(self.all_items, self.all_labels))
        needle = self.filter_text.lower()
        return [
            (item, label)
            for item, label in zip(self.all_items, self.all_labels)
            if needle in label.lower()
        ]

    def _clamp_index(self, count: int) -> None:
        if count <= 0:
            self.index = 0
        elif self.index >= count:
            self.index = count - 1
        elif self.index < 0:
            self.index = 0

    def _move(self, delta: int) -> None:
        entries = self._filtered_entries()
        if not entries:
            self.index = 0
            return
        self.index = (self.index + delta) % len(entries)

    def setup_key_bindings(self) -> None:
        @self.kb.add("up")
        def _(event):
            self._move(-1)

        @self.kb.add("down")
        def _(event):
            self._move(1)

        @self.kb.add("k")
        def _(event):
            if self.filtering:
                self.filter_text += "k"
                self.index = 0
            else:
                self._move(-1)

        @self.kb.add("j")
        def _(event):
            if self.filtering:
                self.filter_text += "j"
                self.index = 0
            else:
                self._move(1)

        @self.kb.add("/")
        def _(event):
            if self.searchable:
                self.filtering = True

        @self.kb.add("backspace")
        def _(event):
            if self.filtering:
                if self.filter_text:
                    self.filter_text = self.filter_text[:-1]
                    self.index = 0
                else:
                    self.filtering = False

        @self.kb.add("enter")
        def _(event):
            entries = self._filtered_entries()
            if not entries:
                return
            self._clamp_index(len(entries))
            self.result = entries[self.index][0]
            event.app.exit(result=self.result)

        @self.kb.add("escape")
        def _(event):
            if self.filtering or self.filter_text:
                self.filtering = False
                self.filter_text = ""
                self.index = 0
                return
            event.app.exit(result=None)

        @self.kb.add("c-c")
        def _(event):
            event.app.exit(result=None)

        @self.kb.add("<any>")
        def _(event):
            if not self.filtering:
                return
            for ch in event.data:
                if ch.isprintable():
                    self.filter_text += ch
                    self.index = 0

    def get_tokens(self) -> List[Tuple[str, str]]:
        entries = self._filtered_entries()
        self._clamp_index(len(entries))

        tokens: List[Tuple[str, str]] = [("class:menu.title", f"  {self.title}\n")]
        if self.filtering or self.filter_text:
            cursor = "▌" if self.filtering else ""
            tokens.append(("class:menu.filter", f"  Filter: {self.filter_text}{cursor} \n"))
        tokens.append(("class:frame.bg", "\n"))

        if not entries:
            tokens.append(("class:menu.item.dim", "   (No matching items)\n"))
        else:
            # Keep long lists comfortably windowed around the active cursor
            max_visible = 16 if self.full_screen else len(entries)
            start = 0
            if len(entries) > max_visible:
                start = max(0, min(self.index - max_visible // 2, len(entries) - max_visible))
            end = min(len(entries), start + max_visible)

            if start > 0:
                tokens.append(("class:menu.item.dim", f"   ↑ {start} more above\n"))

            for idx in range(start, end):
                _, label = entries[idx]
                if idx == self.index:
                    tokens.append(("class:menu.selected", f"  ▸ {label} \n"))
                else:
                    tokens.append(("class:menu.item", f"    {label} \n"))

            if end < len(entries):
                tokens.append(("class:menu.item.dim", f"   ↓ {len(entries) - end} more below\n"))

        if not self.full_screen:
            tokens.append(("class:frame.bg", "\n"))
            tokens.append(("class:menu.item.dim", "  (↑/↓ or j/k navigate · Enter select · Esc exit)"))
        return tokens

    def _get_preview_tokens(self) -> List[Tuple[str, str]]:
        if not self.preview_fn:
            return []
        entries = self._filtered_entries()
        if not entries:
            return [("class:menu.preview.meta", "\n  No item selected.")]
        self._clamp_index(len(entries))
        return self.preview_fn(entries[self.index][0])

    def _get_header_tokens(self) -> List[Tuple[str, str]]:
        tokens: List[Tuple[str, str]] = [("class:menu.header", " DiscreetType ")]
        if self.subtitle:
            tokens.append(("class:menu.subtitle", f"  {self.subtitle} "))
        return tokens

    def _get_footer_tokens(self) -> List[Tuple[str, str]]:
        parts = ["↑/↓ or j/k Navigate", "Enter Select"]
        if self.searchable:
            parts.append("/ Filter")
        parts.append("Esc Back")
        return [("class:menu.instruction", "  " + "  ·  ".join(parts) + " ")]

    def run(self):
        if not self.all_items:
            return None

        list_window = Window(
            content=FormattedTextControl(self.get_tokens),
            left_margins=[],
            right_margins=[],
            style="class:frame.bg" if self.full_screen else "",
        )

        if self.full_screen:
            if self.preview_fn:
                preview_window = Window(
                    content=FormattedTextControl(self._get_preview_tokens),
                    wrap_lines=False,
                    style="class:frame.bg",
                )
                body = VSplit(
                    [
                        Window(
                            content=FormattedTextControl(self.get_tokens),
                            width=Dimension(weight=5, min=36),
                            style="class:frame.bg",
                        ),
                        Window(width=1, char="│", style="class:menu.border"),
                        Window(width=2, style="class:frame.bg"),
                        preview_window,
                    ],
                    style="class:frame.bg",
                )
            else:
                body = list_window

            layout = Layout(
                HSplit(
                    [
                        Window(
                            content=FormattedTextControl(self._get_header_tokens),
                            height=1,
                            style="class:menu.subtitle",
                        ),
                        Window(height=1, style="class:frame.bg"),
                        body,
                        Window(
                            content=FormattedTextControl(self._get_footer_tokens),
                            height=1,
                            style="class:menu.instruction",
                        ),
                    ],
                    style="class:frame.bg",
                )
            )
        else:
            layout = Layout(HSplit([list_window]))

        app = Application(
            layout=layout,
            key_bindings=self.kb,
            style=self.style,
            full_screen=self.full_screen,
            erase_when_done=self.erase_when_done,
        )

        return app.run()


def select_item(
    title: str,
    items: List[Any],
    labels: Optional[List[str]] = None,
    full_screen: bool = True,
    erase_when_done: bool = True,
    subtitle: Optional[str] = None,
    searchable: bool = False,
    preview_fn: Optional[PreviewFn] = None,
    theme_key: Optional[str] = None,
) -> Any:
    """Utility function to run the interactive selector."""
    selector = InteractiveSelector(
        title=title,
        items=items,
        labels=labels,
        full_screen=full_screen,
        erase_when_done=erase_when_done,
        subtitle=subtitle,
        searchable=searchable,
        preview_fn=preview_fn,
        theme_key=theme_key,
    )
    return selector.run()
