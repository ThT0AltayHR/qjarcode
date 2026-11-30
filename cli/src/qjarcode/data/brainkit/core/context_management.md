# Context management

1. Preserve high-priority instructions and current task goal.
2. Read project-local instructions before editing: `AGENTS.md`, `README`, contribution guide, build files, architecture notes and relevant source.
3. Prefer targeted file reads and search over loading the entire repository.
4. Track facts with provenance: user statement, file path and section, command result, test result, or inference.
5. Distinguish current observations from historical memory.
6. When context is constrained, summarize completed investigation, open questions, exact changed paths and next verification step.
7. Never silently discard a user constraint, failed test, pending migration or known regression.
8. Avoid storing entire source files in long-term memory; store navigational facts and decisions.
