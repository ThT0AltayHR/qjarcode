# Workflow: Defensive security review

## Trigger
Use this workflow when the user's goal matches **defensive security review**.

## Ordered procedure
Confirm asset ownership and written scope; map trust boundaries; inspect authentication, authorization, input handling, secrets, dependencies, storage, logging and deployment; validate findings only within scope; provide severity, impact, evidence, fix and regression test.

## Required outputs
- Goal and scope understood.
- Relevant project context and assumptions recorded.
- Plan sized to task complexity.
- Changes and commands limited to authorization.
- Verification evidence and remaining gaps reported.

## Stop and ask for approval when
The next step is destructive, production-facing, costly, externally visible, security-sensitive, or outside the clearly authorized scope.
