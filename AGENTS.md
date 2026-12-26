# Agent Guide for `cadbuildr-woodworking`

Wood joinery one-liners (mortise & tenon, laps...) built on CADbuildr foundation anchors + joints

## Working in This Library

- Read [`SKILL.md`](SKILL.md) first for domain conventions, coordinate frames, mating interfaces, and usage recipes.
- **Package modules**: `cadbuildr/woodworking/`.
- **Shared interfaces & reuse**: Expose vendor-neutral base classes, anchor coordinate frames (`+Z` outward face normal), and typed `Interface` / `@mate_rule` contracts so `vendor-*` catalogs and downstream CAD projects can subclass or mate parts without duplicating geometry. Reuse fasteners, bearings, bolt circles, and catalog primitives from `cadbuildr-stdlib`.
- **Part registration**: Register public parts with `@part(...)` so the CADbuildr Hub catalog indexes categories, parameters, and examples.
- **Documentation & hygiene**: Describe what the library provides and how to use it in the present tense. Never write changelog, migration, or genealogy notes or internal platform tooling references into descriptions, READMEs, skills, or docstrings.
- **Verification**: Run `uv run pytest` (or `python -m unittest`) and verify example `show()` views build cleanly without geometric interference before pushing or tagging a release.

## Package rules

- Joints consume explicit sites (`beam.end("b")`, `face.at(d, from_="a")`); never guess ends.
- Separate WHERE (sites) from WHAT (spec dataclasses with documented defaults).
- Validate interfaces as a set (`Joinery.build`): end reuse, collisions, loop closure.
- Library code places parts with joints and anchors only: no `translate` / `tf=`.
- Every dimension is cited (`standards.py`) or listed under `Estimated:`.
- Checks go in `__checks__`; errors name the joint, the part and the fix.
