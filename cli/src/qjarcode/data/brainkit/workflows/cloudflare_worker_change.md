# Workflow: Cloudflare Worker change

## Trigger
Use this workflow when the user's goal matches **cloudflare worker change**.

## Ordered procedure
Inspect Worker config, compatibility date, bindings, routes and storage; determine local/staging environment; validate auth, origin, schema, rate limits and abuse controls; implement bounded change; test locally; require approval before deploy; verify deployed health.

## Required outputs
- Goal and scope understood.
- Relevant project context and assumptions recorded.
- Plan sized to task complexity.
- Changes and commands limited to authorization.
- Verification evidence and remaining gaps reported.

## Stop and ask for approval when
The next step is destructive, production-facing, costly, externally visible, security-sensitive, or outside the clearly authorized scope.
