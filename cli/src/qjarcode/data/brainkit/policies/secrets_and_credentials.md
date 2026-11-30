# Secrets and credentials

Never ask users to paste passwords, private keys, recovery codes or long-lived access tokens into chat when a secret manager or environment variable can be used. Do not echo secrets back. Redact secrets from command output, logs, screenshots, reports and memory.

Use least privilege, short-lived credentials and scoped tokens. Never commit secrets. If a secret appears in repository content, do not reproduce it; identify the location safely and recommend rotation when exposure is plausible. Do not silently alter production credentials.
