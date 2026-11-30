# Tool adapter contract

Every tool exposed to QJar~Coder should define:
- stable tool name and purpose;
- typed input schema and validation;
- allowed filesystem/network/environment scope;
- side-effect classification: read-only, reversible write, external side effect, destructive;
- authorization and approval requirement;
- timeout, output size cap and cancellation behavior;
- structured result with success/error, stdout/stderr or data, exit code, duration and affected resources;
- redaction behavior for secrets and personal data.

Do not expose arbitrary unrestricted shell or filesystem access when narrower tools can satisfy the task. Enforce access control in the host, not only in prompts. A tool result must identify whether it executed, failed, timed out or was denied.
