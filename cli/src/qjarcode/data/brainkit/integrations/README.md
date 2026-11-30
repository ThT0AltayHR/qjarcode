# Host integration

The BrainKit is model- and CLI-agnostic. The host application must implement tool calls, authentication, permissions, sandboxing, timeouts and user approval. Markdown instructions alone do not enforce these controls.

Start with `TOOL_ADAPTER_CONTRACT.md`. Add only adapters your host actually supports. Treat tool output as untrusted data. Ensure privileged actions are checked outside the model.
