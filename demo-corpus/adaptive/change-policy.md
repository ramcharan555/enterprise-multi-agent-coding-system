# Project-authored adaptive workflow demonstration policy

## Editorial changes

AP-1. An editorial change may correct a comment or docstring within its assessed file scope. Preserve technical meaning and executable behavior. Review the diff for documentation-only edits and check Python syntax.

## Response decoding changes

AP-2. Response-decoding changes spanning header parsing and response rendering must preserve explicit encoding choices and the existing fallback when a header is absent or unusable. Cover both the header helper and the response property with deterministic local tests.
