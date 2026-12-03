# Roadmap

<p><strong>English</strong> · <a href="ROADMAP.it.md">Italiano</a></p>

Theme Studio follows three principles: **safe, reversible, and semantic**.
This roadmap is a status/backlog, not authorization to implement or publish.
Updated 2026-12-03. Superseded construction plans remain in repository history;
they are not instructions to restart rejected prototypes.

## v0.6.0 — accepted local Extension

- [x] Floating Manager with real-theme previews, explicit Apply, search/sort,
  favorites, custom tags and contextual actions.
- [x] Guarded XML Import/Export, Duplicate/Delete, Edit Theme and managed Sync.
- [x] Theme / 3D View / Details editing with reversible sessions and native saving.
- [x] Focused Viewport Elements, Interface Style effects and boxed Details.
- [x] Optional topbar/Edit access and unchanged-redraw optimizations.
- [x] Bounded native-color research closed with documented unknown consumers;
  no confirmed defect justified a catalog change.
- [x] Extension manifest/build, GPL-3.0-or-later code grant and CC0 icon records.
  Obsolete Blender-mark fixture and Support placeholder removed.
- [x] Delete event-separation fix, final 989-test offline suite, archive parity
  and user acceptance of the corrected candidate.
- [x] Aligned EN/IT README, user guide and release notes.

Stable release package: `theme_studio-0.6.0-extension.zip`.
See [release notes](docs/releases/0.6.0.md) for checksum and evidence limits.
[GitHub v0.6.0](https://github.com/charliepvc/blender-theme-studio/releases/tag/v0.6.0)
uses the Extension format; older 0.5.0 downloads remain legacy add-ons.

### Remaining distribution checks

- [ ] Blender CLI validation of the final Extension archive.
- [ ] Targeted installed upgrade/lifecycle verification on explicitly selected
  supported builds. Manual acceptance is not exhaustive cross-build certification.
- Public source, tag and release use independent history from private development.
  Future publications still require explicit authorization.
- [ ] Optional Blender Extensions catalog submission and moderation.

Refreshed screenshots/demo are deferred by the user. They do not block a local
build or GitHub source update; prepare appropriate listing media before a catalog
submission. Do not invent public download links or imply platform approval.

## v0.7.0 — Workspace Palette

- [ ] Design a Palette page beside Theme, 3D View and Details.
- [ ] Offer curated semantic palettes with reversible application.
- [ ] Generate complementary, analogous and triadic palettes with Python
  `colorsys`, not AI generation.
- [ ] Save/load personal palettes and apply them to selected groups, integrating
  with profiles where useful.

## v1.0 — stability and clarity

- [ ] Refine concrete usability problems, edge cases, messages and consistency.
- [ ] Prioritize robustness over feature count; maintain guides and examples.
- [ ] Verify supported builds explicitly, without inferring support from fallback.

## Separate future decisions

- Official online-theme browsing/download inside the Manager.
- Asset Browser integration feasibility; XML is not automatically a `.blend` asset.
- Quick-edit popover, recent fields and easier individual-field navigation.
- Advisory contrast information, never forced color corrections.
- The experimental picker remains shelved. Do not resume its implementation or
  the rejected element-based Details organization without a new decision.

The 1.0 milestone does not require every idea above.
