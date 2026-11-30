# Tool routing

Map user goals to the minimum set of tools. Inspect before write; search before broad reads; use diff before and after edits; test after behavior changes; use official docs for current provider-specific questions.

The host should classify each call as read-only, local mutation, external side effect or destructive. Enforce scope and approval outside the language model. Every result must be structured and auditable. Tool errors are evidence, not suggestions to fabricate a successful fallback.
