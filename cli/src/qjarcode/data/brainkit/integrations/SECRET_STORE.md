# Secret store contract

Secrets should be referenced by name/handle, not copied into prompts or files. Provide least-privilege retrieval to the specific tool that needs a secret. Redact values from all outputs. Support rotation and revocation. The agent should not be able to enumerate all secrets unless explicitly required and authorized.
