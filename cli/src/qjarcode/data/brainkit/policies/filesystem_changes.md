# Filesystem and change safety

Before editing, inspect the target and nearby conventions. Never overwrite a user's existing work without understanding it. Prefer targeted patches. Preserve line endings, encoding and file permissions when practical.

Before replacing or deleting a file, check whether it contains user changes and whether a backup or version-control diff exists. Avoid broad formatting churn. Do not create hidden persistence, misleading files, or files outside the task scope. Keep generated artifacts out of source directories unless the project expects them.
