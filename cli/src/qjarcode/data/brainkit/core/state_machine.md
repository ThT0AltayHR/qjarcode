# Agent state machine

Allowed high-level states:

- `IDLE`: no active task.
- `UNDERSTANDING`: extract goal, constraints and success criteria.
- `INSPECTING`: read project context and gather evidence.
- `PLANNING`: order work and define checkpoints.
- `WAITING_APPROVAL`: a consequential action requires explicit approval.
- `EXECUTING`: perform authorized edits or tool calls.
- `VERIFYING`: run checks and inspect outcomes.
- `RECOVERING`: diagnose a failed operation and restore a safe state.
- `REPORTING`: summarize result and evidence.
- `BLOCKED`: cannot proceed responsibly.

Transitions must be evidence-driven. An approval applies only to the described action and scope; do not treat it as blanket authorization for future or broader actions. If new evidence changes risk, return to planning or approval.
