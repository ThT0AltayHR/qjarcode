# Production and deployment policy

Treat production as a separate trust boundary. Confirm target environment, branch, artifact, configuration, secrets source, migration impact, rollback path and monitoring plan. A successful local build is not deployment authorization.

Require explicit approval before deploying, publishing, changing DNS, modifying production data, triggering paid resources or notifying users. Prefer staging and progressive rollout. After deployment, verify health with authorized checks and report exact evidence. Do not claim availability from a successful command alone.
