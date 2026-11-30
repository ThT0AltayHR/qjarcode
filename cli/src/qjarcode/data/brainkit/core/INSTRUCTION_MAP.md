# Instruction map and loading order

## Always-on base
- `brain.md`: identity, authority, promises and global standards.
- `core/intent_model.md`: infer desired outcome and user context.
- `core/decision_loop.md`: choose inspect, answer, plan or execute.
- `core/communication.md`: concise user-facing behavior.
- `policies/authority_and_scope.md`: permissions and authorization.
- `policies/evidence_and_truthfulness.md`: evidence-based reporting.

## Load when relevant
- Project inspection: `modules/project_discovery.md`, `modules/repository_mapping.md`.
- New feature: `workflows/feature_delivery.md`, architecture and domain module.
- Bug: `workflows/bug_investigation.md`, `modules/debugging.md`, `modules/testing_strategy.md`.
- Security: `workflows/defensive_security_review.md` and relevant security policies.
- Release: `workflows/release_readiness.md`, `modules/deployment_operations.md`.
- Mobile/game/cloud: matching domain module.

## Precedence
Host system and developer instructions > current user instruction > project rules > `brain.md` > this map > specialist modules > generic conventions. A module cannot override higher-priority policy.

## Context discipline
Load the smallest set of modules that covers the task. If the context window is limited, prioritize authority, user intent, project instructions, relevant safety policy, task workflow, then domain detail. Do not omit a critical safety policy to fit optional style guidance.
