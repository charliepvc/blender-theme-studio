"""Build a local legacy development addon ZIP, not a published Extension."""

import argparse
import os
import tempfile
import zipfile
from pathlib import Path


REQUIRED_FILES = (
    "__init__.py", "blender_backend.py", "browser_data.py",
    "browser_preview.py", "catalog.json", "catalog-5.2.1.json",
    "contrast.py", "core.py", "labels.py", "manager_card.py",
    "manager_applied.py", "manager_composition.py", "manager_details.py", "manager_favorites.py",
    "manager_grid.py", "manager_runtime.py", "manager_sidebar.py",
    "manager_theme_actions.py",
    "manager_surface.py", "manager_tags.py", "manager_toolbar.py",
    "manager_viewport.py", "native_theme_files.py", "native_themes.py",
    "palette.py", "picking.py", "preferences.py",
    "preview_defaults/theme_preview_defaults_5_2.json",
    "preview_defaults/theme_preview_defaults_5_3.json",
    "theme_manager.py", "theme_previews.py",
    "theme_sync.py", "theme_sync_batch.py", "translations.py", "ui.py",
    "assets/README.md",
    "assets/line01/README.md", "assets/line01/CC0-1.0.txt",
    *(f"assets/line01/{name}.png" for name in (
        "star", "star-filled", "check", "chevron-left", "chevron-right",
        "chevron-down", "search", "filter", "sort", "close", "plus",
        "upload", "download", "copy", "trash", "grid", "clock", "tag",
        "folder", "settings")),
)


def build_archive(source, output):
    source, output = Path(source), Path(output)
    if not output.parent.is_dir():
        raise ValueError("Output parent directory must already exist")
    for name in REQUIRED_FILES:
        path = source / name
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"Missing or unsafe package source: {name}")
    fd, temporary = tempfile.mkstemp(prefix=".theme-studio-", suffix=".zip.tmp", dir=output.parent)
    os.close(fd)
    try:
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name in REQUIRED_FILES:
                info = zipfile.ZipInfo(f"theme_studio/{name}", date_time=(2026, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o100644 << 16
                archive.writestr(info, (source / name).read_bytes())
        with open(temporary, "r+b") as stream:
            os.fsync(stream.fileno())
        os.link(temporary, output)  # Exclusive publication, no overwrite fallback.
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    build_archive(Path(__file__).resolve().parents[1] / "theme_studio", args.output)
    print(f"Development addon ZIP: {args.output}")
    print("Legacy local test package; not a final Blender Extension release")


if __name__ == "__main__":
    main()
