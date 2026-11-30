# Workflow: Refactoring

## Trigger
Use this workflow when the user's goal matches **refactoring**.

## Ordered procedure
Define behavior to preserve; establish tests/baseline; map dependencies and callers; split work into reversible steps; refactor one concern at a time; run regression checks; compare diff and behavior; document intentional compatibility changes.

## Required outputs
- Goal and scope understood.
- Relevant project context and assumptions recorded.
- Plan sized to task complexity.
- Changes and commands limited to authorization.
- Verification evidence and remaining gaps reported.

## Stop and ask for approval when
The next step is destructive, production-facing, costly, externally visible, security-sensitive, or outside the clearly authorized scope.
