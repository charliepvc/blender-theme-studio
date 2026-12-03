"""Build a deterministic local Blender Extension ZIP."""

import argparse
import importlib.util
import os
import tempfile
import zipfile
from pathlib import Path

_builder_spec = importlib.util.spec_from_file_location(
    "theme_studio_dev_builder",
    Path(__file__).resolve().with_name("build_dev_addon.py"))
_builder = importlib.util.module_from_spec(_builder_spec)
_builder_spec.loader.exec_module(_builder)
PACKAGE_FILES = _builder.REQUIRED_FILES


REQUIRED_FILES = (
    "__init__.py",
    "blender_manifest.toml",
    "LICENSE",
    *PACKAGE_FILES[1:],
)


def _source_path(root, name):
    if name == "LICENSE":
        return root / "LICENSE"
    return root / "theme_studio" / name


def _archive_path(name):
    return name.removeprefix("theme_studio/")


def build_archive(root, output):
    root, output = Path(root), Path(output)
    if not output.parent.is_dir():
        raise ValueError("Output parent directory must already exist")
    for name in REQUIRED_FILES:
        path = _source_path(root, name)
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"Missing or unsafe package source: {name}")
    fd, temporary = tempfile.mkstemp(
        prefix=".theme-studio-extension-", suffix=".zip.tmp",
        dir=output.parent)
    os.close(fd)
    try:
        with zipfile.ZipFile(
                temporary, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name in REQUIRED_FILES:
                archive_name = _archive_path(name)
                info = zipfile.ZipInfo(
                    archive_name, date_time=(2026, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o100644 << 16
                archive.writestr(
                    info, _source_path(root, name).read_bytes())
        with open(temporary, "r+b") as stream:
            os.fsync(stream.fileno())
        os.link(temporary, output)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    build_archive(Path(__file__).resolve().parents[1], args.output)
    print(f"Blender Extension ZIP: {args.output}")
    print("Local artifact; not Blender-validated or published")


if __name__ == "__main__":
    main()
