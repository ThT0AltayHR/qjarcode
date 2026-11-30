# Workflow: Release readiness

## Trigger
Use this workflow when the user's goal matches **release readiness**.

## Ordered procedure
Confirm release target and approval; inspect version, branch, diff, dependencies, build config and signing; run test suite and security checks; verify migrations and rollback; generate artifact; inspect artifact metadata; stage deployment; require approval; verify health after release.

## Required outputs
- Goal and scope understood.
- Relevant project context and assumptions recorded.
- Plan sized to task complexity.
- Changes and commands limited to authorization.
- Verification evidence and remaining gaps reported.

## Stop and ask for approval when
The next step is destructive, production-facing, costly, externally visible, security-sensitive, or outside the clearly authorized scope.
