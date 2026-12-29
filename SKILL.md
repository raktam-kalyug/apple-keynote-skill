---
name: apple-keynote
description: >-
  Create, edit, design, inspect, control, and export native presentations directly in the
  Apple Keynote app on macOS using AppleScript and a declarative JSON builder. Use whenever
  the user asks to make, build, generate, update, redesign, export (PDF, PPTX, PNG/JPEG,
  QuickTime movie, HTML), or present slides, pitch decks, lessons, storyboards, visual frames,
  or image slideshows in Keynote on their Mac.
license: MIT
metadata:
  version: "1.0"
  last-verified: "2026-12-29"
  target-app: "Keynote 14.4 (macOS)"
---

# Apple Keynote

Directly create, edit, inspect, present, and export native `.key` presentations in macOS
**Keynote** using [scripts/keynote_helper.py](./scripts/keynote_helper.py) (zero-dependency
Python 3 + `osascript`).

- **Dictionary & enum reference:** [references/keynote-sdef-cheatsheet.md](./references/keynote-sdef-cheatsheet.md)
- **Working example deck spec:** [examples/sample-deck.json](./examples/sample-deck.json)

## Prerequisites & Sandbox Note

- Works on macOS with `/Applications/Keynote.app` installed.
- Commands that talk to Keynote over Apple Events (`osascript`) require running outside any
  sandbox that blocks Mach/Apple Events IPC. The first time Antigravity controls Keynote, macOS
  may prompt the user to allow **Automation** access to Keynote.
- No third-party Python packages are required.

## Core Workflow

1. **Clarify deck goal & format.**
   - Audience, slide count, tone/theme, aspect ratio (`1920x1080` widescreen default,
     `1080x1920` vertical Shorts/Reels, `1080x1080` square, `1280x720` HD), and requested
     outputs (`.key`, `.pdf`, `.pptx`, PNG slide images, or QuickTime movie).
   - If editing an existing `.key` file, inspect it first (`inspect`) and prefer saving to a new
     output path (`--out`) unless the user explicitly asks to overwrite in place.

2. **Check live theme and layout names (when using non-default themes).**
   ```bash
   python3 -B ~/.gemini/config/skills/apple-keynote/scripts/keynote_helper.py themes
   python3 -B ~/.gemini/config/skills/apple-keynote/scripts/keynote_helper.py layouts --file "<deck.key>"
   ```

3. **Author a declarative JSON deck spec.**
   - Copy/adapt [examples/sample-deck.json](./examples/sample-deck.json).
   - Coordinate system: origin `[0, 0]` is **top-left**, in slide points/pixels (`width` × `height`).
   - Keep generous margins (e.g. `80–120px` on `1920x1080`), clear visual hierarchy (title ≥ 48pt,
     section heading 28–36pt, body 18–24pt, captions 14–16pt), and avoid overlapping boxes.
   - Use **native elements** that Keynote AppleScript controls cleanly:
     - `text` — rich text items with PostScript `font` (e.g. `AvenirNext-Bold`, `HelveticaNeue`),
       `size`, and hex `color` (`#RRGGBB`).
     - `card` — **native 1×1 table workaround** supporting solid `background_color`, `text`,
       `font`, `size`, `color`, `alignment`, and `vertical_alignment`. Use this whenever you need
       colored callout boxes, KPI tiles, header bars, or solid slide backgrounds (because Keynote
       AppleScript cannot recolor native `shape` fills directly). Note: Keynote keeps a subtle
       thin theme border on 1×1 tables, and a full-bleed `card` covers native slide numbers.
     - `image` — local PNG/JPG/TIFF/GIF/HEIC/PDF placed at exact bounds with optional `opacity`,
       `rotation`, and accessibility `description`.
     - `table` — multi-row/column native tables with headers, alternating row colors, formulas
       (`=SUM(...)`), widths/heights, alignment, and text wrapping.
     - `chart` — native Keynote charts (`vertical_bar_2d`, `horizontal_bar_2d`, `pie_2d`,
       `line_2d`, `area_2d`, `stacked_vertical_bar_2d`, `scatterplot_2d`, etc.). For `pie_2d`
       with `group_by: "column"`, Keynote plots **row 1 across `column_names`** (single-column
       `[[10],[20],[30]]` renders `100%`; see [references/keynote-sdef-cheatsheet.md](./references/keynote-sdef-cheatsheet.md)).
     - `line` — straight lines from `start: [x1, y1]` to `end: [x2, y2]`.
     - `shape` — default Keynote rectangle/shape container (note: fill/stroke colors must be
       adjusted manually in Keynote or substituted with `card` / `image`).
   - For complex custom graphics (gradients, rounded cards, icons, diagrams, custom-styled charts),
     render crisp transparent PNGs at 2× resolution first (or generate images) and place them as
     `image` elements on the slide.

4. **Build and export slide previews.**
   ```bash
   python3 -B ~/.gemini/config/skills/apple-keynote/scripts/keynote_helper.py build \
     --spec "<deck.json>" \
     --out "<output.key>" \
     --export-png "<preview_dir>"
   ```
   Optional flags on `build`: `--export-pdf <path.pdf>`, `--export-pptx <path.pptx>`,
   `--export-movie <path.m4v>`, `--open` (keep document open and bring Keynote to front).

5. **Visually inspect every exported slide.**
   - Read each exported PNG from `<preview_dir>` using `read_file` to check layout, text clipping
     or overflow, contrast, alignment, chart legibility, and table cell wrapping.
   - Fix any visual defects in the JSON spec, rebuild, and re-check the updated PNGs before
     delivering.

6. **Deliver final files & next actions.**
   - Provide clickable `file://` links to the saved `.key` file and any exported PDF/PPTX/movie
     or PNG files.

## Editing, Image Slides, Exports & Playback

- **Inspect an existing presentation:**
  ```bash
  python3 -B ~/.gemini/config/skills/apple-keynote/scripts/keynote_helper.py inspect --file "<deck.key>"
  ```
  (Use `--active` instead of `--file` to inspect the frontmost open presentation.)

- **Edit an existing presentation** (update title/body/notes/transition, add slides, delete slides):
  ```bash
  python3 -B ~/.gemini/config/skills/apple-keynote/scripts/keynote_helper.py edit \
    --file "<input.key>" --spec "<edits.json>" --out "<output.key>"
  ```

- **Create slides directly from a batch of images** (1 slide per image, centered/fitted on canvas):
  ```bash
  python3 -B ~/.gemini/config/skills/apple-keynote/scripts/keynote_helper.py image-slides \
    --images img1.png img2.png --theme "Basic Black" --width 1920 --height 1080 --out "<output.key>"
  ```
  (Pass `--titles` to show each image's filename stem as a subtle caption.)

- **Export an existing `.key` deck:**
  ```bash
  python3 -B ~/.gemini/config/skills/apple-keynote/scripts/keynote_helper.py export \
    --file "<deck.key>" --format pdf --out "<deck.pdf>" --pdf-quality Best
  python3 -B ~/.gemini/config/skills/apple-keynote/scripts/keynote_helper.py export \
    --file "<deck.key>" --format pptx --out "<deck.pptx>"
  python3 -B ~/.gemini/config/skills/apple-keynote/scripts/keynote_helper.py export \
    --file "<deck.key>" --format png --out "<slides_dir>"
  python3 -B ~/.gemini/config/skills/apple-keynote/scripts/keynote_helper.py export \
    --file "<deck.key>" --format movie --out "<deck.m4v>" --movie-format format1080p
  ```
  (Use `.m4v` for H.264/HEVC preset exports; Keynote 14.4 rejects `.mov` for those presets. Use
  `--no-skipped-slides` / `--no-slide-numbers` / `--no-all-stages` to explicitly disable flags.)

- **Control slideshow playback:**
  ```bash
  python3 -B ~/.gemini/config/skills/apple-keynote/scripts/keynote_helper.py control start --file "<deck.key>" --from-slide 1
  python3 -B ~/.gemini/config/skills/apple-keynote/scripts/keynote_helper.py control next
  python3 -B ~/.gemini/config/skills/apple-keynote/scripts/keynote_helper.py control prev
  python3 -B ~/.gemini/config/skills/apple-keynote/scripts/keynote_helper.py control stop
  ```

## Known Keynote AppleScript Limits

- **No element build-in / build-out animations** via AppleScript (`transition properties` works
  between slides, including `magic move`, `dissolve`, `push`, etc., but per-object animations
  must be added in Keynote's Animate Inspector).
- **No direct shape fill/stroke/corner-radius setters** — use `card` (colored 1×1 `table`) or
  placed PNG graphics instead.
- **No text paragraph alignment setter on `text item`** — use `card` (table cell) when exact
  horizontal/vertical text alignment is required.
- **No chart axis/series color customization** via AppleScript — charts inherit the active
  Keynote theme's palette. Pick a matching theme (e.g., `Basic Black`/`Black` for dark slides vs
  `Basic White` for light slides) or embed a rendered chart PNG when exact brand colors are mandatory.
- **Native `line` and `shape` contrast on dark backgrounds:** default lines/shapes inherit theme
  strokes from `document theme`. Choose a dark theme (`Basic Black` / `Black`) rather than placing
  a dark full-bleed `card` over `Basic White` when using lines, shapes, or charts.
- **Skipped slides in `inspect` and PNG exports:** Keynote reports `slide_number: -1` for skipped
  slides (`inspect` also includes a 1-based `slide_index` for `edit` targeting), and Keynote 14.4
  excludes skipped slides from `slide images` PNG/JPEG exports.
