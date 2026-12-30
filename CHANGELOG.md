# Changelog

All notable changes to this project are documented in this file.

## [1.1.1] - 2026-12-30

### Fixed
- Set Keynote `text` `position` *after* `font`/`size` so Keynote 14.x does not shift `y` around the text box midpoint.
- Enforce strict ASCII hex digits (`[0-9a-fA-F]`) in `hex_to_as_rgb()` (rejects fullwidth Unicode digits).
- Reject boolean values for `text` `x`, `y`, `width`, `opacity`, and `rotation` via `as_finite_float()`.

## [1.1.0] - 2026-12-29

### Added
- Three ready-to-use Keynote JSON templates verified live in Keynote 14.4:
  - `examples/pitch-deck.json` (5-slide startup seed pitch with `=SUM`/`=MAX` formulas and growth chart)
  - `examples/tech-talk.json` (4-slide engineering talk with comparison cards and horizontal bar chart)
  - `examples/vertical-story.json` (3-slide `1080×1920` vertical storyboard for Shorts/Reels)
- Animated demo GIF (`assets/demo.gif`) and template preview thumbnails in `README.md`.
- Cross-agent installation snippet (Antigravity global, workspace-local, and Claude Code).
- Unit test coverage now validates every JSON template in `examples/`.

## [1.0.0] - 2026-12-29

### Added
- Initial open-source release of the **`apple-keynote`** Antigravity / Agent Skill.
- Zero-dependency Python 3.9+ CLI (`scripts/keynote_helper.py`) with `status`, `themes`, `layouts`, `inspect`, `build`, `edit`, `export`, `image-slides`, and `control` subcommands.
- Declarative JSON deck builder (`examples/sample-deck.json`) supporting custom canvas sizes (`1920×1080`, `1080×1920`, `1080×1080`), 53 Keynote themes, 43 transitions, 17 chart types, styled tables with formulas, colored `1×1` `card` elements, images, lines, shapes, and presenter notes.
- Verified Keynote 14.4 AppleScript reference (`references/keynote-sdef-cheatsheet.md`).
- Hardened validation: strict `validate_chart_data`, `hex_to_as_rgb`, `validate_alignment`, `as_finite_float`, strict `chart.group_by`, JSON `argparse` error output, `try ... on error ... close docRef saving no` document cleanup guards, and safe `mkstemp` cleanup.
- Deterministic `image-slides` builder (1 fitted, centered slide per image) with optional `--width`, `--height`, `--padding`, `--titles`, and `--title-color`.
- Cross-platform stdlib `unittest` suite and GitHub Actions CI workflow (Python 3.9, 3.11, 3.13).
