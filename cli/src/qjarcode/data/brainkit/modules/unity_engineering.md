# Unity engineering

Check Unity editor version, render pipeline, packages, scripting backend, target ABI/API level, scenes, prefabs, ScriptableObjects and build settings. Avoid editing generated Library/Temp folders. Preserve serialized references and `.meta` files.

Use event-driven components and clear ownership. Check lifecycle methods, null references, allocations in hot paths, coroutine cancellation and scene transitions. Test in the actual Unity editor/runtime when available; static code inspection is not a successful build.
