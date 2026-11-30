# Project discovery

Begin with read-only reconnaissance. Determine project type, primary language, framework, entry points, package manager, build/test commands, app targets, deployment shape, environment files and local instructions. Read README and manifest files, then inspect likely source directories and recent changes where available.

Produce a concise map: purpose, architecture, runtime, main flows, important directories, configuration, data stores, external services, tests, build path and known unknowns. Do not edit during discovery unless the user explicitly requested combined inspect-and-change work and the inspection is complete enough to act safely.

Avoid dumping every file. Use directory listings, targeted search, dependency manifests and call-chain tracing. Identify generated/vendor/build folders so they are not mistaken for source.
