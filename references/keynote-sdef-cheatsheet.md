# Keynote 14.4 AppleScript (`Keynote.sdef`) Reference

Extracted directly from `/Applications/Keynote.app/Contents/Resources/Keynote.sdef` on Keynote 14.4.

## Coordinate System & Colors

- **Coordinates:** `{x, y}` in points/pixels from the **top-left** corner of the slide.
- **Standard canvas sizes:**
  - Widescreen 16:9: `width: 1920`, `height: 1080`
  - Standard 4:3: `width: 1024`, `height: 768`
  - Vertical 9:16 (Shorts/Reels): `width: 1080`, `height: 1920`
  - Square 1:1 (Instagram/LinkedIn): `width: 1080`, `height: 1080`
- **AppleScript colors:** 16-bit RGB `{R, G, B}` where each channel is `0..65535` (multiply 8-bit `0..255` by `257`). `keynote_helper.py` accepts `#RRGGBB` hex strings and converts automatically.
- **Font names:** `font` accepts PostScript names (preferred for reliable weight/style) or display names, e.g.:
  - `HelveticaNeue`, `HelveticaNeue-Medium`, `HelveticaNeue-Bold`, `HelveticaNeue-Light`, `HelveticaNeue-Italic`
  - `AvenirNext-Regular`, `AvenirNext-Medium`, `AvenirNext-DemiBold`, `AvenirNext-Bold`, `AvenirNext-Heavy`
  - `SFProDisplay-Regular`, `SFProDisplay-Semibold`, `SFProDisplay-Bold` (if installed)
  - `Georgia`, `Georgia-Bold`, `Menlo-Regular`, `Menlo-Bold`

## Document Properties

| Property | Access | Type | Notes |
| --- | --- | --- | --- |
| `document theme` | rw | `theme` | Use `theme "Name"` |
| `width` / `height` | rw | `integer` | Slide dimensions |
| `slide numbers showing` | rw | `boolean` | Toggle slide numbers |
| `auto loop` | rw | `boolean` | Loop slideshow |
| `auto play` | rw | `boolean` | Play immediately on open |
| `auto restart` | rw | `boolean` | Restart after idle |
| `maximum idle duration` | rw | `integer` | Seconds before restart |
| `current slide` | rw | `slide` | Currently viewed/selected slide |

## Slide Properties

| Property | Access | Type |
| --- | --- | --- |
| `base layout` | rw | `slide layout` (modern term for master slide) |
| `title showing` | rw | `boolean` |
| `body showing` | rw | `boolean` |
| `skipped` | rw | `boolean` |
| `slide number` | r | `integer` (1-based) |
| `default title item` | r | `shape` |
| `default body item` | r | `shape` |
| `presenter notes` | rw | `rich text` |
| `transition properties` | rw | `{transition effect, transition duration, transition delay, automatic transition}` |

## Transition Effects (43)

`no transition effect`, `magic move`, `shimmer`, `sparkle`, `swing`, `object cube`,
`object flip`, `object pop`, `object push`, `object revolve`, `object zoom`, `perspective`,
`clothesline`, `confetti`, `dissolve`, `drop`, `droplet`, `fade through color`, `grid`, `iris`,
`move in`, `push`, `reveal`, `switch`, `wipe`, `blinds`, `color planes`, `cube`, `doorway`,
`fall`, `flip`, `flop`, `mosaic`, `page flip`, `pivot`, `reflection`, `revolving door`, `scale`,
`swap`, `swoosh`, `twirl`, `twist`, `fade and move`.

## Legacy Chart Types (`add chart`, 17)

- **2D:** `pie_2d`, `vertical_bar_2d`, `stacked_vertical_bar_2d`, `horizontal_bar_2d`,
  `stacked_horizontal_bar_2d`, `area_2d`, `stacked_area_2d`, `line_2d`, `scatterplot_2d`
- **3D:** `pie_3d`, `vertical_bar_3d`, `stacked_vertical_bar_3d`, `horizontal_bar_3d`,
  `stacked_horizontal_bar_3d`, `area_3d`, `stacked_area_3d`, `line_3d`
- **Grouping:** `chart row`, `chart column`

## Table / Range / Cell Properties

- **Horizontal alignment (`alignment`):** `auto align`, `left`, `center`, `right`, `justify`
- **Vertical alignment (`vertical alignment`):** `top`, `center`, `bottom`
- **Cell format (`format`):** `automatic`, `checkbox`, `currency`, `date and time`, `fraction`,
  `number`, `percent`, `pop up menu`, `scientific`, `slider`, `stepper`, `text`, `duration`,
  `rating`, `numeral system`
- **Formulas:** set cell `value` to a string starting with `=` (e.g. `"=SUM(B2:B4)"`).
- **Styling:** `background color`, `text color`, `font name`, `font size`, `text wrap`,
  `width` (column), `height` (row).

## Export Formats & Options

- **Formats:** `HTML`, `QuickTime movie`, `PDF`, `slide images`, `Microsoft PowerPoint`, `Keynote 09`
- **Image formats:** `JPEG`, `PNG`, `TIFF` (`compression factor`: `0.0..1.0` for JPEG)
- **PDF image quality:** `Good`, `Better`, `Best`
- **Movie formats:** `format360p`, `format540p`, `format720p`, `format1080p`, `format2160p`, `native size`
- **Movie codecs (native size):** `h264`, `AppleProRes422`, `AppleProRes4444`, `AppleProRes422LT`, `AppleProRes422HQ`, `AppleProRes422Proxy`, `HEVC`
- **Movie framerates (native size):** `FPS12`, `FPS2398`, `FPS24`, `FPS25`, `FPS2997`, `FPS30`, `FPS50`, `FPS5994`, `FPS60`
- **Print styles (`export style`):** `IndividualSlides`, `SlideWithNotes`, `Handouts`
- **Boolean options:** `all stages`, `skipped slides`, `borders`, `slide numbers`, `date`, `rawKPF`, `include comments`

## Practical Workarounds

1. **Colored rectangle / banner / KPI tile:** AppleScript cannot set `shape` fill color. Use a
   `card` element (implemented as a 1×1 headerless `table` with `background color`, `text color`,
   `alignment`, `vertical alignment`). Note: Keynote retains a subtle thin gray table border.
2. **Slide background color:** Place a full-bleed `card` (`x: 0, y: 0, width: W, height: H`) as
   the first element on the slide (or place a full-bleed background PNG image). Note: a full-bleed
   `card` sits above native slide numbers — choose a dark theme like `Basic Black` / `Black` when
   you want native slide numbers, lines, shapes, and chart labels readable on dark slides.
3. **Bold / italic / custom weights:** Pass PostScript font names like `AvenirNext-Bold` or
   `HelveticaNeue-Bold` directly to `font` / `font name`.
4. **Element layering:** Elements appear back-to-front in the order they are added to the slide.
   Add backgrounds/cards first, then images/charts/tables, then text overlays last.
5. **Default placeholders:** Setting `"title_showing": false` and `"body_showing": false` on
   custom slides ensures theme placeholders never peek behind your elements.
6. **Keynote 14.4 AppleScript quirks (verified live):**
   - Always use `tell <slide> ... make new <item> ... end tell` (passing `at <slide>` directly can
     fail with error `-10000: AppleEvent handler failed`).
   - `make new table` fails with `Invalid column count` when initialized below `2×2`. Create `2×2`,
     set header/footer counts to `0`, then delete row 2 and column 2 for a true `1×1` card.
   - Theme names follow macOS locale spelling (e.g., `Dynamic Colour`, `Basic Colour`,
     `Bold Colour`, `Colour Gradient`). Always verify via `keynote_helper.py themes`.
   - **Movie exports:** H.264/HEVC preset exports (`format720p`, `format1080p`, or `native size` +
     `h264`/`HEVC`) fail on `.mov` with `Keynote got an error: ".mov" (6)`. Use **`.m4v`** instead.
   - **`pie_2d` data orientation:** With `group_by: "column"`, Keynote plots **row 1 across
     `column_names`** (e.g. `column_names: ["A", "B", "C"]`, `row_names: ["Share"]`,
     `data: [[20, 30, 50]]`). A single-column `[[10],[20],[30]]` renders one `100%` slice.
   - **`inspect` skipped slides:** Keynote returns `slide_number: -1` for skipped slides; use
     `slide_index` (1-based) when targeting slides in `edit`.
   - **`slide images` export:** Keynote 14.4 excludes skipped slides from PNG/JPEG image exports
     even when `skipped slides:true` is passed.
