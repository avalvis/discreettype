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
    A clean, terminal-native keyboard-navigable selection menu with optional
    live filtering and code preview.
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

        tokens: List[Tuple[str, str]] = [("class:sel.title", f" {self.title}"), ("", "\n")]
        if self.subtitle and self.full_screen:
            tokens.append(("class:sel.subtitle", f" {self.subtitle}"))
            tokens.append(("", "\n"))
        if self.filtering or self.filter_text:
            cursor = "_" if self.filtering else ""
            tokens.append(("class:sel.filter", f" Filter: {self.filter_text}{cursor}"))
            tokens.append(("", "\n"))
        tokens.append(("", "\n"))

        if not entries:
            tokens.append(("class:sel.item.dim", "   (No matching items)\n"))
        else:
            max_visible = 16 if self.full_screen else len(entries)
            start = 0
            if len(entries) > max_visible:
                start = max(0, min(self.index - max_visible // 2, len(entries) - max_visible))
            end = min(len(entries), start + max_visible)

            if start > 0:
                tokens.append(("class:sel.item.dim", f"   ↑ {start} more above\n"))

            for idx in range(start, end):
                _, label = entries[idx]
                if idx == self.index:
                    # Keep newline outside the selected style so highlight never bleeds
                    tokens.append(("class:sel.pointer", " › "))
                    tokens.append(("class:sel.selected", f"{label} "))
                    tokens.append(("", "\n"))
                else:
                    tokens.append(("class:sel.item", f"   {label}\n"))

            if end < len(entries):
                tokens.append(("class:sel.item.dim", f"   ↓ {len(entries) - end} more below\n"))

        tokens.append(("", "\n"))
        hints = ["↑/↓ or j/k to navigate", "Enter to select"]
        if self.searchable:
            hints.append("/ to filter")
        hints.append("Esc to go back")
        tokens.append(("class:sel.instruction", f" ({', '.join(hints)})"))
        return tokens

    def _get_preview_tokens(self) -> List[Tuple[str, str]]:
        if not self.preview_fn:
            return []
        entries = self._filtered_entries()
        if not entries:
            return [("class:sel.preview.meta", "\n No item selected.")]
        self._clamp_index(len(entries))
        return self.preview_fn(entries[self.index][0])

    def run(self):
        if not self.all_items:
            return None

        if self.full_screen and self.preview_fn:
            body = VSplit(
                [
                    Window(
                        content=FormattedTextControl(self.get_tokens),
                        width=Dimension(weight=5, min=36),
                    ),
                    Window(width=1, char="│", style="class:sel.border"),
                    Window(width=2),
                    Window(
                        content=FormattedTextControl(self._get_preview_tokens),
                        wrap_lines=False,
                    ),
                ]
            )
            layout = Layout(HSplit([body]))
        else:
            layout = Layout(
                HSplit([Window(content=FormattedTextControl(self.get_tokens), left_margins=[], right_margins=[])])
            )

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
