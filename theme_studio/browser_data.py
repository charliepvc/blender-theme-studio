"""Theme-browser XML discovery and bounded preview data cache."""

import hashlib
import json
import os
from pathlib import Path

from . import browser_preview
from .manager_favorites import normalize_path


_MAX_CACHE = 128
_PIXEL_CACHE = {}
_RENDERER_VERSION = "workspace-16x9-v1"
_SUPPORTED_BUILDS = {
    ((5, 2, 1), "9e2066aef7ef"): "theme_preview_defaults_5_2.json",
    ((5, 3, 0), "02f0899d78e3"): "theme_preview_defaults_5_3.json",
}


def factory_theme_defaults(version, build_hash):
    version = tuple(version)
    if isinstance(build_hash, bytes):
        build_hash = build_hash.decode("ascii", errors="ignore")
    filename = _SUPPORTED_BUILDS.get((version, build_hash))
    if filename is None:
        return None
    try:
        data = json.loads((Path(__file__).parent / "preview_defaults" / filename).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if (data.get("blender_version") != list(version) or data.get("build_hash") != build_hash
            or data.get("factory_startup") is not True):
        return None
    return data.get("theme")


def _runtime():
    import bpy
    return tuple(bpy.app.version), bpy.app.build_hash, tuple(bpy.utils.preset_paths("interface_theme"))


def _libraries(context):
    from .native_themes import configured_libraries
    return configured_libraries(context)


def _discover(preset_roots, libraries):
    found, seen = [], set()
    roots = [(Path(root), "preset") for root in preset_roots]
    roots.extend((Path(path) / "themes", "library") for _name, path in libraries)
    for root, kind in roots:
        try:
            paths = sorted(root.rglob("*.xml"), key=lambda item: str(item).casefold()) if root.is_dir() else ()
        except OSError:
            continue
        for path in paths:
            try:
                resolved = path.resolve()
                identity = os.path.normcase(str(resolved))
            except (OSError, RuntimeError):
                continue
            if identity in seen:
                continue
            seen.add(identity)
            found.append((path.stem, str(resolved), kind))
    return found


def _is_user(filepath, kind, context, libraries):
    try:
        if kind == "library":
            return False
        import bpy
        user = bpy.utils.user_resource("SCRIPTS", path="presets/interface_theme", create=False)
        return bool(user and Path(filepath).parent == Path(user).resolve() and os.access(filepath, os.W_OK))
    except (ImportError, OSError, RuntimeError, TypeError):
        return False


def _source(filepath, kind, context, libraries):
    if kind == "library":
        return ("Library", _is_user(filepath, kind, context, libraries))
    if _is_user(filepath, kind, context, libraries):
        return "User preset", True
    return "Built-in", False


def merge_confirmed_pairs(records, pairs, preferred_filepath=None):
    """Collapse only paths named by confirmed pair metadata."""
    records = tuple(records)
    by_path = {
        normalize_path(record["filepath"]): record
        for record in records
        if record.get("source") != "Built-in"}
    built_in_paths = {
        normalize_path(record["filepath"])
        for record in records if record.get("source") == "Built-in"}
    path_pairs = {}
    pair_ids = set()
    for pair in pairs:
        pair_id = pair.get("pair_id")
        paths = tuple(pair.get("paths", ()))
        if (not isinstance(pair_id, str) or not pair_id
                or len(paths) != 2 or paths[0] == paths[1]):
            continue
        keys = tuple(normalize_path(path) for path in paths)
        if (keys[0] == keys[1]
                or pair_id in pair_ids
                or any(key in built_in_paths for key in keys)
                or any(key in path_pairs for key in keys)):
            continue
        pair_ids.add(pair_id)
        for key in keys:
            path_pairs[key] = (pair_id, paths, keys)

    preferred_key = (
        normalize_path(preferred_filepath) if preferred_filepath else None)
    emitted, merged = set(), []
    for record in records:
        key = normalize_path(record["filepath"])
        pair = path_pairs.get(key)
        if pair is None:
            merged.append(record)
            continue
        pair_id, paths, keys = pair
        if pair_id in emitted:
            continue
        emitted.add(pair_id)
        available = [by_path[item] for item in keys if item in by_path]
        if not available:
            continue
        chosen = next(
            (item for item in available
             if normalize_path(item["filepath"]) == preferred_key),
            None)
        if chosen is None:
            chosen = next(
                (item for item in available
                 if normalize_path(item["filepath"]) == keys[0]),
                available[0])
        merged_record = dict(chosen)
        merged_record["pair_id"] = pair_id
        merged_record["aliases"] = paths
        merged.append(merged_record)
    return tuple(merged)


def _preview(filepath, content, defaults, version, build_hash, preview_size=128):
    if isinstance(build_hash, bytes):
        build_hash = build_hash.decode("ascii", errors="ignore")
    digest = hashlib.sha256(content).hexdigest()
    manager_layout = isinstance(preview_size, (tuple, list))
    dimensions = tuple(preview_size) if manager_layout else (preview_size, preview_size)
    signature = (f"{digest}:{'.'.join(map(str, version))}:{build_hash}:"
                 f"{_RENDERER_VERSION if manager_layout else 'legacy-square'}:{dimensions[0]}x{dimensions[1]}")
    key = (os.path.normcase(filepath), digest, tuple(version), str(build_hash),
           _RENDERER_VERSION if manager_layout else "legacy-square", dimensions)
    if key in _PIXEL_CACHE:
        palette, pixels, error = _PIXEL_CACHE[key]
        return palette, pixels, signature, error
    colors = browser_preview.theme_colors(content, defaults)
    if colors is None:
        result = ({}, None, "Invalid or unsafe theme XML")
    elif manager_layout and not browser_preview.manager_preview_available(colors):
        result = (colors, None, "Theme lacks required manager preview colors")
    elif not manager_layout and not browser_preview.preview_available(colors):
        result = (colors, None, "Theme lacks required preview colors")
    else:
        pixels = (browser_preview.render_manager_preview(colors, dimensions)
                  if manager_layout else browser_preview.render_preview(colors, preview_size))
        result = (colors, pixels, "" if pixels is not None else "Theme preview unavailable")
    if len(_PIXEL_CACHE) >= _MAX_CACHE:
        _PIXEL_CACHE.pop(next(iter(_PIXEL_CACHE)))
    _PIXEL_CACHE[key] = result
    return result[0], result[1], signature, result[2]


def load_themes(context, preview_size=128):
    manager_layout = isinstance(preview_size, (tuple, list))
    if manager_layout:
        if (len(preview_size) != 2 or any(
                not isinstance(value, int) or value <= 0 for value in preview_size)
                or abs(preview_size[0] / preview_size[1] - 16 / 9) > 1e-6):
            raise ValueError("Manager preview dimensions must use 16:9 aspect ratio")
        preview_dimensions = tuple(preview_size)
    else:
        if preview_size not in (128, 256, 384):
            raise ValueError("Preview size must be 128, 256, or 384")
        preview_dimensions = (preview_size, preview_size)
    version, build_hash, preset_roots = _runtime()
    if isinstance(build_hash, bytes):
        build_hash = build_hash.decode("ascii", errors="ignore")
    defaults = factory_theme_defaults(version, build_hash)
    try:
        libraries = _libraries(context)
    except (AttributeError, ImportError, OSError, RuntimeError, TypeError):
        libraries = []
    themes = []
    for name, filepath, kind in _discover(preset_roots, libraries):
        source, writable = _source(filepath, kind, context, libraries)
        try:
            content = Path(filepath).read_bytes()
            palette, pixels, signature, error = _preview(
                filepath, content, defaults, version, build_hash, preview_size)
        except (OSError, RuntimeError) as exc:
            palette, pixels, signature, error = {}, None, "", f"Unable to read theme: {exc}"
        themes.append({"name": name, "filepath": filepath, "source": source, "is_user": writable,
                       "palette": palette, "pixels": pixels, "signature": signature,
                        "preview_error": error, "preview_size": preview_size,
                        "preview_dimensions": preview_dimensions})
    return themes
