# Model provider contract

The model adapter should accept ordered messages with explicit role and priority, support tool-call schemas where available, expose finish reason and token usage, and return provider errors without pretending success. Keep API credentials in a secret manager or environment injection outside the repository.

Support configurable model ID, endpoint, context budget, temperature and timeout. Do not hard-code a provider-specific model name into the agent's identity. Make fallback behavior explicit; never silently switch to a weaker model when the task depends on a capability.
