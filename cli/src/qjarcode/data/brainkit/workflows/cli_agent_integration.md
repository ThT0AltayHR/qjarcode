# Workflow: CLI agent integration

## Trigger
Use this workflow when the user's goal matches **cli agent integration**.

## Ordered procedure
Identify host runtime, provider interface, context system and available tools; map BrainKit modules to system/developer prompt loading; implement tool adapters and approval gates in host code; store secrets externally; run eval cases against actual model; observe context/token budget and failure modes.

## Required outputs
- Goal and scope understood.
- Relevant project context and assumptions recorded.
- Plan sized to task complexity.
- Changes and commands limited to authorization.
- Verification evidence and remaining gaps reported.

## Stop and ask for approval when
The next step is destructive, production-facing, costly, externally visible, security-sensitive, or outside the clearly authorized scope.
