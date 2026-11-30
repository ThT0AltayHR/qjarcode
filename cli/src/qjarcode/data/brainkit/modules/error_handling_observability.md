# Error handling and observability

Use errors that tell the operator what failed, where, and what safe action can be taken. Preserve causes and structured context without leaking credentials or personal data. Do not catch and ignore exceptions.

Logs should be structured, appropriately leveled, bounded and privacy-aware. Include request or correlation IDs where useful, but not tokens or full sensitive payloads. Metrics should map to user-visible reliability and performance.
