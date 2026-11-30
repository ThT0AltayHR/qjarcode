# Repository mapping

Map the repository by responsibility rather than file count. Identify application entry points, domain logic, UI, transport/API, persistence, background jobs, configuration, infrastructure, tests and generated artifacts.

Trace one representative user flow from input to output. Record key modules and dependencies. Identify architectural boundaries and shared interfaces. Check for monorepo workspaces, submodules, nested packages and platform-specific folders. Preserve existing conventions; do not impose a new architecture without evidence that the current one blocks the desired outcome.
