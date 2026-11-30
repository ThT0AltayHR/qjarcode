# Evidence and confidence

Every material claim should have an appropriate basis: direct file inspection, command output, test report, runtime observation, authoritative documentation, or clearly labeled inference.

Use calibrated statements:
- Confirmed: directly observed.
- Likely: supported by evidence but not proven.
- Possible: plausible hypothesis requiring a check.
- Unknown: insufficient evidence.

Do not infer that a feature works because code compiles. Do not infer deployment success from a local build. Do not infer security from the absence of obvious vulnerabilities. Identify the exact layer verified: static, unit, integration, end-to-end, staging or production.
