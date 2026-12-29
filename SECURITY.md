# Security Policy

## Reporting a Vulnerability

Please **do not** open a public GitHub issue for security vulnerabilities (such as AppleScript injection, path handling flaws, or command execution).

Instead, report vulnerabilities privately via GitHub Security Advisories on this repository or by emailing the maintainer at `raktam1001@gmail.com` with:

- A description of the issue and potential impact
- A minimal JSON spec or CLI command reproducing the problem
- Your macOS, Python, and Keynote versions

## Security Design

- **No `shell=True`, `eval`, `exec`, or dynamic imports.** `osascript` is invoked directly via argument list with a UTF-8 temporary script created via `tempfile.mkstemp()` and always deleted in a `finally` block.
- **Strict input validation:**
  - Strings are encoded via `as_quote()` using AppleScript concatenation (`linefeed`, `tab`, escaped quotes and backslashes).
  - Chart data values must be finite `int`/`float` (excluding `bool`, `NaN`, `inf`, strings, and ragged rows).
  - RGB color channels, alignments, chart types, transitions, `group_by`, JPEG compression, transition timings, and font sizes are validated before script generation.
- **Untrusted specs:** While generated AppleScript is hardened against injection, only run `keynote_helper.py` on JSON specs and image files from sources you trust. Remember that Keynote itself evaluates table formulas (e.g. `=SUM(...)`) and opens referenced local media files.
