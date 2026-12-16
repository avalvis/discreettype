from typing import Dict, List, Optional, Tuple


LANGUAGE_DISPLAY_NAMES: Dict[str, str] = {
    "python": "Python",
    "typescript": "TypeScript",
    "javascript": "JavaScript",
    "rust": "Rust",
    "go": "Go",
    "cpp": "C++",
    "c++": "C++",
    "sql": "SQL",
    "bash": "Bash",
    "sh": "Bash",
}

CATEGORY_LABELS: Dict[str, str] = {
    "brackets": "Brackets & Delimiters  () [] {} <>",
    "quotes": "Quotes & Backticks     ' \" `",
    "punctuation": "Colons & Punctuation   : ; , .",
    "operators": "Operators & Symbols    = + - * / ! & | =>",
    "indentation": "Whitespace & Newlines  space / tab / enter",
    "numbers": "Number Row             0-9",
    "case_mismatch": "Shift / Case Accuracy  a vs A",
    "identifiers": "Identifiers & Words    a-z _",
}

CATEGORY_TIPS: Dict[str, str] = {
    "brackets": "Slow down slightly on shifted delimiters; practice paired hand rhythm on () [] {}.",
    "quotes": "Anchor your right pinky on quotes/backticks before resuming identifier speed.",
    "punctuation": "Watch colon/semicolon and comma placement at statement boundaries.",
    "operators": "Focus on top-row shifted operators (=, +, -, _, =>, ->) with deliberate keystrokes.",
    "indentation": "Use Tab or steady Enter rhythm on line breaks rather than rushing transitions.",
    "numbers": "Keep fingers returning to home row after reaching for the number row.",
    "case_mismatch": "Hold Shift cleanly through capital letters instead of releasing early.",
    "identifiers": "Prioritize steady cadence on variable names and underscores over burst speed.",
}

BRACKET_CHARS = set("()[]{}<>")
QUOTE_CHARS = set("'\"`")
PUNCTUATION_CHARS = set(":;,.")
OPERATOR_CHARS = set("=+-*/!&|?^~%@\\#$")


def format_language_name(language: str) -> str:
    """Return canonical display name for a programming language."""
    if not language:
        return "Unknown"
    return LANGUAGE_DISPLAY_NAMES.get(language.lower(), language.title())


def format_char_token(ch: str) -> str:
    """Human-readable representation of a single character for analytics."""
    if ch == " ":
        return "Space"
    if ch == "\n":
        return "Enter"
    if ch == "\t":
        return "Tab"
    return ch


def classify_error(expected: str, typed: str) -> str:
    """Classify a single typing mismatch into a meaningful coding error category."""
    if expected in BRACKET_CHARS:
        return "brackets"
    if expected in QUOTE_CHARS:
        return "quotes"
    if expected in PUNCTUATION_CHARS:
        return "punctuation"
    if expected in OPERATOR_CHARS:
        return "operators"
    if expected in {" ", "\t", "\n"}:
        return "indentation"
    if expected.isdigit():
        return "numbers"
    if expected.isalpha() and typed.isalpha() and expected.lower() == typed.lower():
        return "case_mismatch"
    return "identifiers"


def summarize_weak_spots(
    error_categories: Dict[str, int],
    missed_chars: Dict[str, int],
    top_n: int = 3,
) -> Dict[str, object]:
    """Build a structured summary of top error categories, characters, and a coaching tip."""
    sorted_cats: List[Tuple[str, int]] = sorted(
        ((k, v) for k, v in error_categories.items() if v > 0),
        key=lambda item: (-item[1], item[0]),
    )
    sorted_chars: List[Tuple[str, int]] = sorted(
        ((k, v) for k, v in missed_chars.items() if v > 0),
        key=lambda item: (-item[1], item[0]),
    )

    top_categories = [
        (cat, CATEGORY_LABELS.get(cat, cat), count)
        for cat, count in sorted_cats[:top_n]
    ]
    top_chars = [(format_char_token(ch), count) for ch, count in sorted_chars[:5]]
    tip: Optional[str] = CATEGORY_TIPS.get(sorted_cats[0][0]) if sorted_cats else None

    return {
        "top_categories": top_categories,
        "top_chars": top_chars,
        "tip": tip,
        "total_categorized": sum(error_categories.values()),
    }


def score_code_for_weak_spots(code: str, weak_categories: List[str]) -> float:
    """Score how well a snippet exercises the user's weakest character categories."""
    if not code or not weak_categories:
        return 0.0

    weights = {cat: len(weak_categories) - idx for idx, cat in enumerate(weak_categories)}
    score = 0.0
    for ch in code:
        cat = classify_error(ch, "")
        if cat in weights:
            score += weights[cat]
    return score / max(len(code), 1)
