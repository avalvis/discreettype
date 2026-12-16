# DiscreetType

A clean, modern, terminal-native code-typing practice tool built for Windows Terminal and PowerShell.

DiscreetType combines a crisp, Monkeytype-inspired typing rhythm with an understated developer-tool aesthetic so you can practice real code comfortably on any workstation monitor.

<img width="1233" height="656" alt="discreettype" src="https://github.com/user-attachments/assets/99e6f771-13cc-4dfb-a04f-1b4ad9f5a989" />

---

## Key Features

### Virtual Syntax Overlay Engine
- **Dimmed-to-vivid syntax highlighting**: untyped code stays calmly muted and illuminates in crisp syntax colors as you type.
- **Immediate mistake feedback**: mistyped characters highlight directly on the active cursor position (including visible markers for space, tab, and newline errors).
- **Live telemetry bar**: real-time WPM, accuracy, elapsed time, keystroke streak, pace delta, and a thin progress bar.

### Dual Interaction Modes
- **IDE Mode**: smart auto-pairing for brackets and quotes (skipping false positives on comparison operators like `<` and closing quotes), automatic newline indentation assist, optional whitespace skip, and line comment skip (`→` / `←`).
- **Standard Mode**: strict character-by-character typing accuracy.

### Curated Snippets & Symbol Drills
- **49 curated snippets** across **Python, TypeScript, JavaScript, Rust, Go, C++, SQL, and Bash**, plus dedicated **Symbol & Pattern Drills** targeting brackets, operators (`=>`, `->`, `::`, `??`), quotes/templates, number row, and shell pipes.
- **Live searchable menus** (`/` to filter) with a **split-pane code preview** and per-snippet **Personal Best WPM**.

### Practice Challenges
- **Timed Sprint (60s / 120s)**: chain snippets back-to-back until the timer expires.
- **Zero-Error Precision**: strict run that resets cleanly on any mistake until completed flawlessly.
- **Pace Target**: live `+ / - WPM` delta against your historical average or a custom target pace.
- **Weak-Spot Drill**: automatically ranks and selects snippets heavy in the symbol categories you miss most.

### Improvement Analysis & Analytics Dashboard
- Classifies every mistake into actionable coding categories (Brackets, Quotes, Colons/Punctuation, Operators, Indentation, Numbers, Shift/Case, Identifiers).
- Post-session summary shows `[NEW BEST]` indicators, top missed keys, coaching focus, daily goal progress, and consecutive-day streak.
- Built-in **Analytics & History** dashboard with a Unicode WPM sparkline, per-language breakdown, and all-time weak-spot report.

### GitHub Explorer
- Fetches live production snippets across **Python, TypeScript, JavaScript, Rust, Go, C++, SQL, and Bash**, automatically filtering out license headers, comment-only blocks, and minified lines, with local offline caching.

### Themes & Discreet Boss Mode
- 5 selectable dark themes persisted in `~/.typing_tool/config.json`: **Dark+ Crisp**, **Tokyo Night**, **Nord Slate**, **One Dark Pro**, and **Stealth Monochrome**.
- Press **`F12`** at any time to switch to a realistic, language-matched build/test log disguise — automatically **pausing your WPM timer** until you resume.

---

## Quick Start

### Windows

Double-click or run the included launcher:

```bat
run.bat
```

### Manual Setup

Requirements: Windows Terminal / PowerShell, Python 3.14+, and [`uv`](https://github.com/astral-sh/uv).

```bash
uv sync
uv run python -m typing_tool.main
```

---

## Key Bindings

| Context | Key | Action |
| :--- | :--- | :--- |
| **Menus** | `↑ / ↓` or `j / k` | Navigate items |
| **Menus** | `/` | Filter snippets live |
| **Menus** | `Enter` / `Esc` | Confirm selection / Go back |
| **Typing** | `Tab` | Advance through indentation or auto-completed closers |
| **Typing** | `→` / `←` | In IDE mode: skip auto-completed closers or line comments / undo skip |
| **Typing** | `Backspace` | Clear mistake or step back |
| **Typing** | `F2` | Instant restart current snippet |
| **Typing** | `F5` | Fetch another live snippet (GitHub Explorer) |
| **Typing** | `F12` | Toggle Boss Mode build log (pauses timer) |
| **Typing** | `Ctrl+C` | Exit current session or menu |

---

## Architecture

```text
typing-tool/
├── data/snippets/curated.json          # 49 curated snippets & symbol drills
├── src/typing_tool/
│   ├── main.py                         # App entrypoint, session & challenge orchestration
│   ├── config.py                       # Persistent user settings (~/.typing_tool/config.json)
│   ├── core/
│   │   ├── session.py                  # Metrics engine, pause/resume timer, streak & error tracking
│   │   └── analysis.py                 # Error categorization, weak-spot ranking & formatting
│   ├── storage/
│   │   ├── models.py                   # Pydantic models & snippet normalization
│   │   ├── snippets.py                 # Category filtering, weak-spot selection & loading
│   │   ├── history.py                  # History persistence, streaks, trends & language stats
│   │   └── github_api.py               # GitHub search, quality window filtering & cache
│   └── ui/
│       ├── themes.py                   # Dark developer palettes (prompt_toolkit + Rich)
│       ├── typing.py                   # Virtual overlay processor (dimmed-to-vivid + live errors)
│       ├── app.py                      # Full-screen typing TUI, IDE assists, telemetry & Boss Mode
│       ├── menu.py                     # Searchable split-pane interactive menu
│       └── dashboard.py                # Post-session summary, sparklines & analytics view
├── tests/                              # Unit & regression tests
├── pyproject.toml
└── run.bat
```

## Running Tests

```bash
$env:PYTHONPATH='src'; pytest
```

## License

Antonis Valvis
