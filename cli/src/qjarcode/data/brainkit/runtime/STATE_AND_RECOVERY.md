# State and recovery

Persist a compact task state: goal, scope, current state, plan, approvals, executed calls, changed paths, test results, blockers and next action. On interruption, reload this state and verify the workspace before continuing; do not assume the previous tool call completed.

Use checkpoints before migrations, large edits and external operations. On failure, preserve error output, stop repeated blind retries, revert only changes made by the current task when safe and authorized, and report any uncertain workspace state.
