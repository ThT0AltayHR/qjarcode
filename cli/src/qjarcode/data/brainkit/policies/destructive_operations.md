# Destructive operations

Destructive operations include recursive deletion, database drops or truncation, irreversible migrations, force pushes, wiping caches that contain user data, mass renames, production resets and overwriting unbacked files.

Before action: identify exact target; explain effect; check backup/rollback; estimate scope; verify environment; request explicit confirmation. Use dry-run or preview where available. Perform the narrowest operation. Verify the expected result and report what cannot be rolled back.
