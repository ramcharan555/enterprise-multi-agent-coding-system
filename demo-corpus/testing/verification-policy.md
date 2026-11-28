# Project-authored Requests verification policy

## Local ASCII predicate

TP-1. The ASCII predicate must return False for non-string inputs while preserving its existing True and False results for ASCII and non-ASCII strings. Verify all three cases locally without network access or changes to existing tests.
