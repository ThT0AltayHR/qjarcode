# Host integration checklist

- [ ] Provider credentials are injected through secret storage.
- [ ] Model identity is not confused with QJar~Coder profile label.
- [ ] System/developer instruction precedence is preserved.
- [ ] Workspace root is explicit and path traversal is blocked.
- [ ] Shell commands have timeouts, output limits and cancellation.
- [ ] External network targets are scoped and bounded.
- [ ] Destructive and production actions use host-enforced approval.
- [ ] Tool results distinguish success, error, timeout and denial.
- [ ] Secrets are redacted from prompts, logs and reports.
- [ ] Context assembly selectively loads modules.
- [ ] Memory has retention, provenance and deletion controls.
- [ ] Evaluation cases run against the actual model/provider.
