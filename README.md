<p><strong>English</strong> · <a href="README.it.md">Italiano</a></p>

# Theme Studio

## Shape Blender's interface, your way

Theme Studio groups Blender theme controls by purpose, previews edits live and
keeps editing sessions reversible.

## Download 0.6.0 — stable Blender Extension

**[Download Theme Studio 0.6.0](https://github.com/charliepvc/blender-theme-studio/releases/download/v0.6.0/theme_studio-0.6.0-extension.zip)**

Version 0.6.0 is a **stable release**, not a prerelease. It uses Blender's
**Extension** format instead of the legacy add-on ZIP format. Download the
Extension ZIP, not GitHub's automatically generated source archive.

See [0.6.0 release notes](docs/releases/0.6.0.md) and the
[GitHub release](https://github.com/charliepvc/blender-theme-studio/releases/tag/v0.6.0).
Older 0.5.0 downloads remain legacy add-ons and lack the new Manager.

**Updated screenshots and a new demonstration will follow.**
The GitHub release is separate from listing or approval on Blender Extensions.

## What's included

- **Floating Theme Manager:** real-theme previews, search, sorting, favorites,
  custom tags and explicit Apply. Selecting a theme never applies it.
- **Theme actions:** import/export XML, duplicate/delete with safeguards, and
  Edit Theme. Finish the current editing session before using Edit Theme.
- **Managed Sync:** explicit library/personal-preset pairs, guarded paired saves
  and pending work for unavailable destinations. Import alone does not pair.
- **Native editing workspace:** Theme, 3D View and category/context Details,
  with N-panel, Hybrid (default) and Preferences placement.
- **Interface Style:** grouped shape, shading, shadows, icons, text, state
  blending and transparency-checker controls.
- **Viewport Elements:** focused face, edge, vertex, wireframe and orientation
  controls in nine collapsible groups, with Background above them.
- **Optional navigation:** independently show or hide the topbar theme icon
  and Edit → Themes entry; both are enabled by default.
- **Live editing:** Compare, Theme Studio Undo/Redo, reset, direct Discard and
  Finish. Unchanged redraws reuse calculations without throttling live edits.

English is the default UI language. Italian follows Blender's separate
interface and tooltip translation preferences.

## Install

1. Finish or discard any active Theme Studio editing session and back up
   important theme XML/project files.
2. If a legacy Theme Studio add-on is installed, disable it before enabling
   the Extension. Do not run both versions together.
3. Open **Edit → Preferences → Get Extensions**, choose **Install from Disk**
   from its menu and select `theme_studio-0.6.0-extension.zip`.
4. Enable Theme Studio and restart Blender after replacing an older version.
5. Open **Edit → Themes** or the theme icon beside the topbar menus.
   **Theme Studio Workspace** opens editing; **Manage Themes** opens the manager.

Do not install GitHub's automatically generated source archive.
The Manager needs an existing 3D View; it does not convert another editor or
open an independent operating-system window.

### Migrating from the legacy add-on

An Extension has a different Blender package identity. Add-on preferences such
as workspace placement, library selection and navigation toggles are **not
automatically migrated**; review them in Preferences → Add-ons → Theme Studio.
Existing CONFIG-backed favorites, tags, pair records and recovery data retain
their storage locations. No automatic XML import, relocation or deletion runs.

Finish editing before switching versions. Resolve pending recovery with the
appropriate version/build; do not delete recovery data to bypass a warning.

### Updates

Blender manages updates for Extensions installed from a configured repository.
A ZIP installed from disk does not by itself configure an update repository.
Until a distribution repository is available, install newer local ZIPs manually.
Theme Studio has no custom updater.

## Compatibility and verification

The minimum declared Blender version is **5.2.1**. The reference build is
5.2.1 LTS `9e2066aef7ef`; 5.3 remains a development family, not a blanket
compatibility claim. Catalog fallback does not prove compatibility.

The final source passed **989 offline tests**. The user accepted the corrected
0.6.0 Extension candidate, including the Delete confirmation follow-up.
This is manual acceptance, not Blender CLI validation or exhaustive upgrade,
native-dialog, GPU or crash-recovery coverage. Artifact checks, checksum and
remaining limits are recorded in the [release notes](docs/releases/0.6.0.md).

## Important: theme edits are global

- All Blender editors can reflect a live editing session.
- Hiding the panel or closing Preferences does **not** end editing.
- **Compare** temporarily shows the starting theme.
- **Discard** attempts to restore fields still owned by the session, preserving
  detected external changes.
- **Finish** saves a new theme or updates a verified existing theme and ends
  editing. Cancel/Escape dismisses the dialog only. There are no internal
  Keep/Discard alternatives in Finish.
- Saving XML is not saving Blender preferences. Do not use Blender's manual
  Save Preferences during a temporary preview.
- Recovery reduces risk but does not guarantee recovery after every failure.
  Keep separate copies of important themes.

See the [user guide](docs/user/README.md) for safe workflows and native limits.

## Build from source

The standard-library builder creates an explicit allow-listed Extension archive
and refuses to overwrite an existing output:

```bash
python -c "from pathlib import Path; Path('dist').mkdir(exist_ok=True)"
python tools/build_extension.py --output dist/theme_studio-0.6.0-extension.zip
```

This assembles the Extension layout offline. Blender's own
`blender --command extension validate <ZIP>` is a separate check requiring a
Blender executable; offline assembly must not be described as Blender validation.
The legacy development builder remains available for explicitly legacy tests.

## Documentation and feedback

- [User guide](docs/user/README.md) · [Italiano](docs/user/README.it.md)
- [Roadmap](ROADMAP.md) · [Italiano](ROADMAP.it.md)
- [0.6.0 release notes](docs/releases/0.6.0.md)
- [Report an issue](https://github.com/charliepvc/blender-theme-studio/issues)

Include Blender version/build, Theme Studio version, operating system and
reproduction steps. Do not upload personal preferences or private recovery data.

## License

Theme Studio code is licensed under **GPL-3.0-or-later**; see [LICENSE](LICENSE).
Bundled Line 01 icons are CC0, with provenance and license in
`theme_studio/assets/line01/`. Blender's built-in font is used without bundling a
font file. Theme Studio is an independent project, not endorsed by Blender.
