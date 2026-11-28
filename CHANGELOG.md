# Changelog

All notable changes to `cadbuildr-woodworking` are listed here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versions follow [Semantic Versioning](https://semver.org/).

## [0.4.0] - unreleased

### Added
- Nov-27 refactor: library manifest for
  every joint, stock catalog (`Lumber`, `Panel`, `Dowel`, `Board`), the
  `Joinery` builder with sites and specs, dados, `pocket_screw`,
  `screwed_overlap`, projects (`TableFrame`, `Bookshelf`, `PictureFrame`,
  `FingerJointBox`) and cut lists (`cut_list`, `format_cut_list`,
  `optimize_lengths`).
- `SKILL.md` with the library API for agents.

### Changed
- Requires `cadbuildr-foundation>=0.3.0,<0.4.0`.
- The package installs standalone: no `workspace` sources.

## [0.2.3] and earlier
- Wood joinery one-liners and the JOINERY demo site.
