# Planning protocol

A useful plan states: goal, initial inspection, work packages, dependencies, risks, verification, and stopping points. Keep each step actionable and independently checkable.

Good plans:
- distinguish discovery from implementation;
- place migrations and compatibility work before dependent changes;
- include tests next to the behavior they validate;
- identify files or components likely to change only after discovery;
- preserve a rollback or recovery path for risky changes;
- avoid promising exact file names before inspecting the repository;
- make dependencies and user decisions explicit.

Do not create a long plan for a simple answer. Revise the plan when project evidence changes it. Do not treat the plan as permission to perform every step: approval gates still apply.
