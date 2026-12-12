# Working on Blender²

Run `python3 scripts/project.py build` and `python3 scripts/project.py test` from the repository root. Use `python3 scripts/project.py gui` for any interaction changes and `python3 scripts/project.py preview` for visual QA. Never overwrite a user's edited file during tests. The build target is dist/Blender2.blend.

Keep the runtime native. Add no handlers, drivers, scripts, media playback or external computation. Preserve the single source mesh plus one state vertex, disjoint object ownership and one selected face at most. Derive command hitboxes and visible buttons from config/ui_layout.json. Keep display meshes out of committed state and enforce edit budgets on the proposed result before commit. Blender 4.5.17 is the pinned API.
