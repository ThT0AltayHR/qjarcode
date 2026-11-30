# Build and release engineering

Identify exact toolchain and versions. Use the project's canonical clean/build/test commands. Confirm build variant, signing mode, ABI, environment and artifact path. Avoid changing signing keys or release credentials.

A build is verified only when the command exits successfully and the expected artifact exists and is inspectable. A release additionally needs approval, provenance, changelog, migration and rollback checks as appropriate.
