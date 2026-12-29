name: Bug Report
description: Report a bug or Keynote AppleScript compatibility issue
labels: ["bug"]
body:
  - type: textarea
    id: description
    attributes:
      label: What happened?
      description: Clear description of the bug and expected behavior.
    validations:
      required: true
  - type: textarea
    id: repro
    attributes:
      label: Command / JSON Spec to Reproduce
      render: shell
    validations:
      required: true
  - type: textarea
    id: env
    attributes:
      label: Environment
      placeholder: |
        - macOS version:
        - Keynote version (e.g. 14.4):
        - Python version:
    validations:
      required: true
