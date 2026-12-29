## Summary

<!-- Briefly describe what this PR changes and why. -->

## Related Issue

<!-- Fixes #123 (if applicable) -->

## Checklist

- [ ] Code uses Python standard library only (zero external dependencies)
- [ ] All user-controlled strings and numbers are escaped/validated (`as_quote`, `as_finite_float`, `hex_to_as_rgb`, `validate_alignment`, `validate_chart_data`)
- [ ] Keynote document operations use `wrap_doc_guard()` so errors never leak open documents
- [ ] Unit tests added/updated in `tests/test_keynote_helper.py` and pass (`python3 -m unittest discover -s tests -v`)
- [ ] If AppleScript generation changed, tested live on macOS Keynote and visually inspected exported PNGs
- [ ] Docs (`SKILL.md`, `README.md`, `references/keynote-sdef-cheatsheet.md`, `CHANGELOG.md`) updated as needed
