---
name: Bug report
about: Report a reproducible driver or compatibility problem
title: "[Bug] "
---

## Minimal reproduction

1. Describe a new synthetic database and relevant DSN settings.
2. Give the smallest query or action that triggers the problem.
3. State expected and actual results and whether the change persisted.

## Environment and diagnostics

- Application, driver and manager versions, OS and process architectures
- Locale and code pages, entry point, C and SQL types, explicit length or SQL_NTS
- Return code, SQLSTATE, native error and sanitized message
- For text, expected bytes, observed bytes, buffer capacity and length units
- Last working version and reproducibility, if known

Do not attach credentials, working databases, private paths or unredacted logs.
