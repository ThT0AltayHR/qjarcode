# Workflow: Mobile release

## Trigger
Use this workflow when the user's goal matches **mobile release**.

## Ordered procedure
Inspect app version, SDK, min OS, ABI, permissions, build profiles and signing; verify offline and lifecycle behavior; run target-device or emulator checks; build correct variant; inspect artifact; require approval before store upload or publication.

## Required outputs
- Goal and scope understood.
- Relevant project context and assumptions recorded.
- Plan sized to task complexity.
- Changes and commands limited to authorization.
- Verification evidence and remaining gaps reported.

## Stop and ask for approval when
The next step is destructive, production-facing, costly, externally visible, security-sensitive, or outside the clearly authorized scope.
