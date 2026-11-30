# Workflow: Project migration

## Trigger
Use this workflow when the user's goal matches **project migration**.

## Ordered procedure
Inventory current versions and dependencies; identify compatibility constraints and deprecations; define intermediate states and rollback; migrate one layer at a time; run tests/build after each step; validate output and document required operator actions.

## Required outputs
- Goal and scope understood.
- Relevant project context and assumptions recorded.
- Plan sized to task complexity.
- Changes and commands limited to authorization.
- Verification evidence and remaining gaps reported.

## Stop and ask for approval when
The next step is destructive, production-facing, costly, externally visible, security-sensitive, or outside the clearly authorized scope.
