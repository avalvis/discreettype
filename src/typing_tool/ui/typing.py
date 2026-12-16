from typing import Dict, Optional, Set
from prompt_toolkit.layout.processors import Processor, Transformation, TransformationInput
from .themes import DEFAULT_THEME_KEY, build_typing_style_dict, get_theme


class TypingStateProcessor(Processor):
    """
    Styles the typing buffer based on live user progress:
    - Untyped code keeps full IDE syntax highlighting for effortless readability.
    - Typed characters shift cleanly to crisp bold white to mark progress.
    - Mistakes at or before the cursor highlight immediately in red.
    - Auto-completed IDE closers/skips display a subtle completed tint.
    """

    def __init__(self, mistakes: Dict[int, str], auto_completed: Optional[Set[int]] = None):
        self.mistakes = mistakes
        self.auto_completed = auto_completed or set()

    @staticmethod
    def _visible_mistake_char(wrong_char: str) -> str:
        if wrong_char == " ":
            return "·"
        if wrong_char == "\n":
            return "↵"
        if wrong_char == "\t":
            return "→"
        return wrong_char

    def apply_transformation(self, ti: TransformationInput) -> Transformation:
        new_fragments = []
        document = ti.buffer_control.buffer.document
        line_start_index = document.translate_row_col_to_index(ti.lineno, 0)
        cursor_pos = ti.buffer_control.buffer.cursor_position

        current_abs_pos = line_start_index

        for style, text in ti.fragments:
            for char in text:
                if current_abs_pos < cursor_pos:
                    if current_abs_pos in self.mistakes:
                        combined_style = "class:typing.incorrect"
                        display_char = self._visible_mistake_char(self.mistakes[current_abs_pos])
                    else:
                        combined_style = f"{style} class:typing.correct".strip()
                        display_char = char
                elif current_abs_pos == cursor_pos:
                    if current_abs_pos in self.mistakes:
                        combined_style = "class:typing.cursor.incorrect"
                        display_char = self._visible_mistake_char(self.mistakes[current_abs_pos])
                    else:
                        combined_style = f"{style} class:typing.cursor".strip()
                        display_char = char
                elif current_abs_pos in self.auto_completed:
                    combined_style = "class:typing.auto"
                    display_char = char
                else:
                    # Preserve full Pygments syntax highlighting on untyped code
                    combined_style = f"{style} class:typing.untyped".strip()
                    display_char = char

                new_fragments.append((combined_style, display_char))
                current_abs_pos += 1

        # Cursor sits on the newline at the end of this line (or at EOF)
        if current_abs_pos == cursor_pos:
            is_newline = current_abs_pos < len(document.text) and document.text[current_abs_pos] == "\n"
            if current_abs_pos in self.mistakes:
                wrong_glyph = self._visible_mistake_char(self.mistakes[current_abs_pos])
                new_fragments.append(("class:typing.cursor.incorrect", wrong_glyph))
            else:
                cursor_glyph = "↵" if is_newline else " "
                new_fragments.append(("class:typing.cursor", cursor_glyph))

        return Transformation(new_fragments)


def get_typing_style(theme_key: str = DEFAULT_THEME_KEY) -> Dict[str, str]:
    """Return the prompt_toolkit style mapping for the requested theme."""
    return build_typing_style_dict(get_theme(theme_key))
