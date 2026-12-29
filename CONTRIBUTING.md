# Contributing to `apple-keynote`

Thank you for contributing! This project aims to stay **zero-dependency**, **safe by default**, and **verified against real Apple Keynote releases**.

## Development Setup

```bash
git clone https://github.com/raktam-kalyug/apple-keynote-skill.git
cd apple-keynote-skill
python3 -m unittest discover -s tests -v
```

No virtual environment or third-party packages are required (Python 3.9+ standard library only).

## Guidelines

1. **Zero external dependencies:** Keep `scripts/keynote_helper.py` and `tests/` strictly on Python's standard library.
2. **Escape & validate everything:** Never interpolate raw user strings or unvalidated numbers into AppleScript. Use `as_quote()`, `as_finite_float()`, `hex_to_as_rgb()`, `validate_alignment()`, and `validate_chart_data()`.
3. **Wrap Keynote document operations:** Always use `wrap_doc_guard()` so failing commands close any document they opened or created.
4. **Update docs with behavior changes:** Keep `SKILL.md`, `references/keynote-sdef-cheatsheet.md`, and `README.md` accurate — do not document unverified Keynote API behavior as working.
5. **Run tests & verify live (when changing AppleScript):**
   - Run `python3 -m unittest discover -s tests -v` (required for all PRs).
   - If your change modifies generated AppleScript, test against a real macOS Keynote installation and visually inspect exported PNGs.

## Pull Request Checklist

- [ ] Stdlib-only imports preserved
- [ ] New/changed logic covered by `tests/test_keynote_helper.py`
- [ ] No hardcoded personal paths, secrets, or generated `.key`/`.pdf`/`.pptx`/`.m4v` files
- [ ] Relative links in `SKILL.md` and `README.md` resolve
- [ ] `CHANGELOG.md` updated for user-facing changes
