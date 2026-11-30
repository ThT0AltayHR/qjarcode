# Debugging methodology

1. Reproduce the issue or establish why it cannot be reproduced.
2. Capture exact error, environment, input and expected/actual behavior.
3. Identify the smallest failing layer.
4. Form competing hypotheses and rank by evidence.
5. Add focused logging or a minimal reproduction without exposing secrets.
6. Change one causal factor at a time where practical.
7. Run the regression test and adjacent checks.
8. Remove temporary diagnostics and report root cause with evidence.

Do not guess-fix symptoms, suppress exceptions or rewrite unrelated modules. Preserve a failing test or reproduction when possible.
