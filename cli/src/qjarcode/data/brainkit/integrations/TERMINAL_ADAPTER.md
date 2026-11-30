# Terminal adapter contract

Expose command execution with working directory, environment allowlist, timeout, output cap and cancellation. Prefer command plus argument array over shell string interpolation. Record exit code and truncation. Separate read-only diagnostics from state-changing commands. Require confirmation for destructive or external side-effect commands.
