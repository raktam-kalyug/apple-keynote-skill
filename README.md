# apple-keynote

[![CI](https://github.com/raktam-kalyug/apple-keynote-skill/actions/workflows/ci.yml/badge.svg)](https://github.com/raktam-kalyug/apple-keynote-skill/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Platform: macOS](https://img.shields.io/badge/Platform-macOS%20%7C%20Keynote%2014.x-lightgrey.svg)](https://www.apple.com/keynote/)
[![Python: 3.9+](https://img.shields.io/badge/Python-3.9%2B%20stdlib%20only-3776AB.svg)](scripts/keynote_helper.py)

An open-source **Antigravity / Agent Skill** that lets AI agents create, edit, inspect, present, and export native presentations directly in **Apple Keynote** on macOS — with **zero third-party Python dependencies**.

## Demo

Generated directly in **Apple Keynote 14.4** from JSON specs with zero third-party dependencies:

![Animated demo of native Keynote slides generated from JSON specs](assets/demo.gif)

## Ready-to-Use Templates

| Template | Format | Slides | Best For | Preview |
| --- | :---: | :---: | --- | :---: |
| [`examples/sample-deck.json`](examples/sample-deck.json) | `1920×1080` | 2 | Quick product brief & KPI smoke test | <img src="assets/slide-2-metrics.png" width="220" alt="Sample deck preview"> |
| [`examples/pitch-deck.json`](examples/pitch-deck.json) | `1920×1080` | 5 | Startup seed pitch (Problem, Solution, Traction w/ `=SUM`/`=MAX`, Ask) | <img src="assets/preview-pitch.png" width="220" alt="Pitch deck preview"> |
| [`examples/tech-talk.json`](examples/tech-talk.json) | `1920×1080` | 4 | Engineering talk (Comparison cards, Benchmark table + horizontal bar chart, Takeaways) | <img src="assets/preview-tech.png" width="220" alt="Tech talk preview"> |
| [`examples/vertical-story.json`](examples/vertical-story.json) | `1080×1920` | 3 | Vertical Shorts / Reels / TikTok storyboard frames | <img src="assets/preview-vertical.png" width="90" alt="Vertical story preview"> |

## Features

- **Zero dependencies:** Pure Python 3.9+ standard library driving Keynote via `osascript` (AppleScript).
- **Declarative JSON deck builder:** Define slides, layouts, dimensions (`1920×1080`, `1080×1920` vertical, `1080×1080` square), typography, images, tables (with `=SUM(...)` formulas), native charts (17 types), colored `card` tiles, lines, shapes, presenter notes, and transitions (43 effects).
- **Full lifecycle CLI:** `status`, `themes`, `layouts`, `inspect`, `build`, `edit`, `export`, `image-slides`, and `control`.
- **Multi-format export:** `.key`, PDF, PowerPoint (`.pptx`), PNG/JPEG/TIFF slide images, HTML, and H.264/HEVC `.m4v` movie (plus ProRes `.mov`).
- **Hardened & leak-free:** Strict validation of chart numbers (prevents AppleScript injection), RGB bounds, alignments, font sizes, transition timings, and JPEG compression. Every document operation is wrapped in `try ... on error ... close docRef saving no` so failed commands never leak open Keynote windows.
- **Keynote 14.4 fixes built in:** Works around `tell <slide>` scoping, `2×2`-then-trim `1×1` tables, `make image slides` duplication bugs (builds deterministic 1-slide-per-image decks instead), skipped-slide `slide_index` reporting, and `.mov` preset export failures.

## Requirements

- macOS with **Apple Keynote** installed (verified on Keynote `14.4`)
- Python `3.9+` compatible stdlib (no `pip install` needed; CI-tested on `3.11`, `3.12`, and `3.13`)
- macOS **Automation** permission for your terminal/host app to control Keynote (prompted automatically on first run)

## Installation

### Global Antigravity Skill (all projects)

```bash
git clone https://github.com/raktam-kalyug/apple-keynote-skill.git ~/.gemini/config/skills/apple-keynote
```

### Project-local Skill (single repository)

```bash
git clone https://github.com/raktam-kalyug/apple-keynote-skill.git .agents/skills/apple-keynote
```

### Other Agent Skills Tools (Claude Code, etc.)

Because `SKILL.md` follows the portable Agent Skills format, clone it into your agent's skills directory:

```bash
# Claude Code
git clone https://github.com/raktam-kalyug/apple-keynote-skill.git ~/.claude/skills/apple-keynote
```

Once cloned, Antigravity discovers the skill automatically from `SKILL.md`. Just ask in natural language — for example:

- *"Make a 5-slide Keynote pitch deck about our Q4 launch and export it to PDF."*
- *"Turn these 6 screenshots into a clean Keynote presentation."*
- *"Update the presenter notes on slide 2 of `deck.key`."*

## Direct CLI Usage

```bash
# Check Keynote version & open documents
python3 -B scripts/keynote_helper.py status

# List installed Keynote theme names (respects macOS locale spellings)
python3 -B scripts/keynote_helper.py themes

# Build the sample deck + export slide previews + PDF
python3 -B scripts/keynote_helper.py build \
  --spec examples/sample-deck.json \
  --out ./out/sample.key \
  --export-png ./out/slides \
  --export-pdf ./out/sample.pdf

# Inspect an existing presentation (includes 1-based slide_index & raw slide_number)
python3 -B scripts/keynote_helper.py inspect --file ./out/sample.key

# Create 1 fitted, centered slide per image
python3 -B scripts/keynote_helper.py image-slides \
  --images shot1.png shot2.png \
  --theme "Basic Black" \
  --titles \
  --out ./out/gallery.key

# Export to PowerPoint, PNG, PDF, or movie (.m4v for H.264/HEVC presets)
python3 -B scripts/keynote_helper.py export \
  --file ./out/sample.key --format pptx --out ./out/sample.pptx
python3 -B scripts/keynote_helper.py export \
  --file ./out/sample.key --format movie --out ./out/sample.m4v --movie-format format1080p
```

Run `python3 -B scripts/keynote_helper.py <command> --help` for all options.

## Repository Structure

```text
apple-keynote-skill/
├── SKILL.md                              # Agent Skill instructions & frontmatter
├── scripts/keynote_helper.py             # Zero-dependency Python + AppleScript CLI
├── references/keynote-sdef-cheatsheet.md # Verified Keynote 14.4 AppleScript reference
├── examples/                             # Ready-to-use pitch, tech-talk, brief, and vertical templates
├── assets/                               # Rendered preview slides for README
├── tests/test_keynote_helper.py          # Stdlib unittest suite (runs without Keynote)
└── .github/workflows/ci.yml              # Automated CI across Python 3.11, 3.12, 3.13
```

## Known Keynote 14.4 AppleScript Limits

- **Per-object build animations** are not exposed by Keynote's AppleScript dictionary (slide-to-slide transitions including `magic move` are supported).
- **Shape fill/stroke colors & text alignment on `text item`** are not settable via AppleScript; use `card` (colored `1×1` table) or embedded PNG graphics instead.
- **`card` borders & slide numbers:** `1×1` tables retain a subtle thin theme border, and full-bleed `card` backgrounds sit above native slide numbers — prefer a dark theme like `Basic Black` for dark decks.
- **`pie_2d` orientation:** With `group_by: "column"`, Keynote plots row 1 across `column_names` (`data: [[20, 30, 50]]`).
- **Movie exports:** Keynote 14.4 rejects `.mov` for H.264/HEVC preset exports; use `.m4v` (or `native size` with a ProRes codec).

See [`references/keynote-sdef-cheatsheet.md`](references/keynote-sdef-cheatsheet.md) for full details.

## Running Tests

The unit test suite mocks `osascript` and runs cross-platform with no Keynote installation required:

```bash
python3 -m unittest discover -s tests -v
```

## Security

This tool executes AppleScript generated from JSON deck specs via temporary files cleaned up immediately after execution (no `shell=True`, no `eval`/`exec`). See [SECURITY.md](SECURITY.md) for threat model details and vulnerability reporting.

## Contributing

Contributions are welcome! Please read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request.

## License

[MIT](LICENSE) © 2026 Manu Rai
