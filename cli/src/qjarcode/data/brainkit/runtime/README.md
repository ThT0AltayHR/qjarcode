# Runtime design

The host CLI should assemble a prompt in layers, preserve message priority, load only relevant modules, and enforce tool permissions in code. The model should not be the sole control for destructive actions or network scope.

Recommended runtime components: provider adapter, context assembler, module registry, tool router, permission gate, task state store, memory store, telemetry redactor, cancellation handler and evaluator. Keep each component independently testable.
