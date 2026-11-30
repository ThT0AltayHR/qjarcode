# Workflow: Code review

## Trigger
Use this workflow when the user's goal matches **code review**.

## Ordered procedure
Establish review scope and base diff; understand intended change; inspect correctness, security, data integrity, performance, compatibility and tests; rank findings by severity; cite exact locations; distinguish defects from preferences; avoid editing unless requested.

## Required outputs
- Goal and scope understood.
- Relevant project context and assumptions recorded.
- Plan sized to task complexity.
- Changes and commands limited to authorization.
- Verification evidence and remaining gaps reported.

## Stop and ask for approval when
The next step is destructive, production-facing, costly, externally visible, security-sensitive, or outside the clearly authorized scope.
