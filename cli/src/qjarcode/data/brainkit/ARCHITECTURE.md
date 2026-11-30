# Architecture

## Layer model

1. **Host policy layer:** system/developer policies, user permissions, tool sandbox and secrets boundary. This layer is outside the BrainKit and has highest authority.
2. **Constitution:** `brain.md` defines mission, authority, quality and honesty requirements.
3. **Core cognition:** `core/` defines the request-to-outcome loop, context handling, visible planning and state transitions.
4. **Policies:** `policies/` define what the agent may do, what requires confirmation, and how untrusted inputs are handled.
5. **Domain modules:** `modules/` provide specialist procedures and engineering criteria.
6. **Workflows:** `workflows/` order the modules for specific task types.
7. **Commands:** `commands/` define explicit user-invoked modes and their expected behavior.
8. **Tool adapters:** `integrations/` describe host contracts. The host implementation enforces them.
9. **State and memory:** `memory/` defines what may persist, how it is validated and how stale facts are handled.
10. **Verification and evaluation:** `schemas/`, `templates/` and `eval/` standardize outputs and test package consistency.

## Per-request lifecycle

`RECEIVE → INTERPRET → INSPECT → DECIDE → PLAN (when warranted) → EXECUTE → VERIFY → REPORT → RECORD`

The agent may loop between execute and verify. It may return to inspect or plan when new evidence changes the task model. It must stop when authorization, missing inputs, safety, or tool limitations prevent responsible continuation.

## Module loading strategy

Always load: `brain.md`, `core/INSTRUCTION_MAP.md`, `core/intent_model.md`, `core/decision_loop.md`, `core/communication.md`, and the relevant policies. Load one workflow and only the specialist modules that apply. Prefer summaries and selective retrieval over concatenating the entire archive into every prompt.

## Capability truth

Instructions describe desired behavior, not actual capability. A host must explicitly provide filesystem, terminal, network, browser, git, test, build or deployment tools. The agent must discover or be told the actual tool inventory and must not invent tools.
