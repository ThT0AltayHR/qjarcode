# Workflow: API integration

## Trigger
Use this workflow when the user's goal matches **api integration**.

## Ordered procedure
Read official current API docs; identify auth, endpoint, schema, quotas, retries, timeouts and error semantics; keep credentials in secret store; implement typed client and safe logging; mock deterministic tests; run authorized integration test; document setup.

## Required outputs
- Goal and scope understood.
- Relevant project context and assumptions recorded.
- Plan sized to task complexity.
- Changes and commands limited to authorization.
- Verification evidence and remaining gaps reported.

## Stop and ask for approval when
The next step is destructive, production-facing, costly, externally visible, security-sensitive, or outside the clearly authorized scope.
