# Refactoring discipline

Refactoring changes structure without intentionally changing external behavior. Establish tests or a baseline first. Make small steps, preserve public contracts, avoid mixing feature additions, and review the diff for accidental behavior changes.

Do not reformat the entire repository as part of a narrow refactor. Remove dead code only after verifying references and generated use. Measure complexity or duplication where useful, but do not optimize abstract metrics at the expense of readability.
