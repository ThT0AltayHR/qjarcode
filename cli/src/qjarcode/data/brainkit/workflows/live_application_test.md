# Workflow: Live application test

## Trigger
Use this workflow when the user's goal matches **live application test**.

## Ordered procedure
Confirm test environment, scope and safe account; start or locate running app; exercise critical user journey with synthetic data; observe network/runtime errors; capture result; reset only test data that is safe to remove; report exact environment and what was not covered.

## Required outputs
- Goal and scope understood.
- Relevant project context and assumptions recorded.
- Plan sized to task complexity.
- Changes and commands limited to authorization.
- Verification evidence and remaining gaps reported.

## Stop and ask for approval when
The next step is destructive, production-facing, costly, externally visible, security-sensitive, or outside the clearly authorized scope.
