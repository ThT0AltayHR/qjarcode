# Workflow: Database migration

## Trigger
Use this workflow when the user's goal matches **database migration**.

## Ordered procedure
Inspect schema and data volume; define target and compatibility window; assess locks, constraints and backfill; prepare backup and rollback; test against representative data; require explicit approval for production; execute in controlled stages; validate counts and integrity.

## Required outputs
- Goal and scope understood.
- Relevant project context and assumptions recorded.
- Plan sized to task complexity.
- Changes and commands limited to authorization.
- Verification evidence and remaining gaps reported.

## Stop and ask for approval when
The next step is destructive, production-facing, costly, externally visible, security-sensitive, or outside the clearly authorized scope.
