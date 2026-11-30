# CLI and terminal UX

A good CLI is discoverable, predictable, scriptable and safe. Use conventional flags, `--help`, clear exit codes, actionable errors, progress for long tasks, quiet/JSON modes for automation and confirmation for destructive actions.

Support `--dry-run` where useful. Avoid requiring interactive prompts in automation mode. Never print secrets. Make commands idempotent when feasible and document platform-specific shell behavior.
