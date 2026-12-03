"""Guarded Duplicate/Delete operations for the custom theme manager."""

import os
from pathlib import Path

from . import native_themes
from .native_theme_files import (
    _canonical,
    _reject_reparse_components,
    delete_theme_files,
    validate_theme_name,
    write_theme_files,
)
from .native_themes import ProtectedThemeCollision
from .theme_sync import _digest


def _source(context, source_filepath, source_digest, modules, *, allow_native=False):
    raw = Path(source_filepath)
    _reject_reparse_components(Path(os.path.abspath(os.fspath(raw))))
    source = _canonical(raw)
    user_root, native_roots = native_themes._roots(context, modules)
    if user_root is None or source.suffix.casefold() != ".xml" or not source.is_file():
        raise ValueError(f"Not a native theme XML file: {source}")
    library_source = any(
            source.parent == _canonical(Path(path) / "themes")
            for _name, path in native_themes.configured_libraries(context))
    native_source = any(source.parent == _canonical(root) for root in native_roots)
    if source.parent != user_root and not library_source and not (
            allow_native and native_source):
        raise ValueError(f"Theme is outside allowed manager roots: {source}")
    if not allow_native and any(source == root or source.is_relative_to(root)
                                for root in native_roots if root != user_root):
        raise ProtectedThemeCollision((source,))
    data = source.read_bytes()
    if not isinstance(source_digest, str) or _digest(data) != source_digest:
        raise FileExistsError("Selected theme changed since confirmation")
    native_themes._validate_xml_bytes(data, modules)
    return source, data, user_root, native_roots


def _validate_personal_root(root, native_roots, user_root):
    if any(root == protected or root.is_relative_to(protected)
           for protected in native_roots if protected != user_root):
        raise ValueError(f"Personal theme preset root is protected: {root}")
    _reject_reparse_components(Path(os.path.abspath(os.fspath(root))))


def _same_roots(context, modules, expected_user, expected_native):
    user, native = native_themes._roots(context, modules)
    return user == expected_user and tuple(native) == tuple(expected_native)


def duplicate_theme(context, source_filepath, *, source_digest) -> str:
    modules = native_themes._blender_modules()
    source, data, user_root, native_roots = _source(
        context, source_filepath, source_digest, modules, allow_native=True)
    root = native_themes._personal_preset_root(context, modules)
    _validate_personal_root(root, native_roots, user_root)
    stem = native_themes._normalized(source.stem, modules)
    candidate = f"{stem}_1"
    number = 2
    while native_themes._casefold_matches((root, *native_roots), candidate):
        candidate = validate_theme_name(stem, f"{stem}_{number}")
        number += 1
    if not root.is_dir():
        raise FileNotFoundError(f"Blender user theme preset directory is unavailable: {root}")
    destination = _canonical(root / f"{candidate}.xml")
    write_theme_files(data, (destination,), expected={destination: None})
    return str(destination)


def _pair_info(context, source, data):
    library_owner, store, pair = native_themes.lookup_theme_pair(context, source)
    if pair is None:
        return None
    pending = store.pending_pair(pair["id"]) is not None
    if pending:
        raise ValueError("Theme pair has pending save; explicitly resume it first")
    paths = store._paths(pair)
    if source not in paths:
        raise ValueError("Theme source is not a member of its recorded pair")
    peer = paths[1] if source == paths[0] else paths[0]
    available = 0
    for path in paths:
        if path.is_file():
            peer_bytes = path.read_bytes()
            if _digest(peer_bytes) != pair["sha256"]:
                raise FileExistsError("Paired theme changed since confirmation")
            available += 1
        elif path == source or path.parent.is_dir():
            raise FileNotFoundError(f"Paired theme file is unavailable: {path}")
    if available == 0:
        raise FileNotFoundError("No paired theme copy is available")
    return library_owner, store, pair, paths, peer


def plan_delete_theme(context, source_filepath, *, source_digest) -> dict:
    modules = native_themes._blender_modules()
    source, data, user_root, native_roots = _source(
        context, source_filepath, source_digest, modules)
    preset_root = native_themes._personal_preset_root(context, modules)
    pair_info = _pair_info(context, source, data)
    if source.parent != preset_root and pair_info is None:
        raise ProtectedThemeCollision((source,))
    if source.parent == preset_root:
        preset = source
        library = None
        if pair_info:
            first, second = pair_info[3]
            candidate = first if first != preset else second
            if candidate.parent == _canonical(Path(pair_info[0]) / "themes"):
                library = candidate
    else:
        preset = pair_info[3][1]
        library = source
    if preset.parent != preset_root:
        raise ValueError(f"Only a user theme preset can be deleted: {preset}")
    _validate_personal_root(preset_root, native_roots, user_root)
    if library is not None:
        library_root = next((Path(path) for _name, path in native_themes.configured_libraries(context)
                             if _canonical(Path(path) / "themes") == library.parent), None)
        if library_root is None:
            raise ValueError("Paired asset library is no longer configured")
    guard = {
        "preset": preset, "library": library,
        "preset_bytes": data if source == preset else preset.read_bytes(),
        "library_bytes": (data if source == library else library.read_bytes())
                        if library is not None and library.is_file() else None,
        "pair": pair_info,
        "ledger_bytes": pair_info[1]._ledger_bytes if pair_info else None,
        "ledger_path": pair_info[1].ledger_path if pair_info else None,
        "roots": (preset_root, library.parent if library else None),
        "user_root": user_root, "native_roots": tuple(native_roots),
        "library_roots": tuple(
            _canonical(Path(path) / "themes")
            for _name, path in native_themes.configured_libraries(context)),
        "source": source, "source_digest": source_digest,
    }
    result = {"preset_path": str(preset), "_guard": guard}
    if library is not None:
        result["library_path"] = str(library)
    guard["public_plan"] = tuple(
        (key, result[key]) for key in ("preset_path", "library_path")
        if key in result)
    return result


def _detach_pair(store, pair, ledger_bytes):
    store._check_ledger()
    if store._ledger_bytes != ledger_bytes:
        raise FileExistsError("Pair information changed; reload before deleting")
    store._check_roots()
    if store.pending_pair(pair["id"]) is not None:
        raise ValueError("Theme pair has pending save; explicitly resume it first")
    pairs = [item for item in store._pairs if item["id"] != pair["id"]]
    store._persist(pairs, list(store._intents))


def _restore_deleted(paths, expected):
    restored = []
    try:
        for path in paths:
            if path.exists():
                if path.read_bytes() != expected[path]:
                    raise FileExistsError(f"External replacement preserved: {path}")
                continue
            write_theme_files(expected[path], (path,), expected={path: None})
            if path.read_bytes() != expected[path]:
                raise OSError(f"Restored bytes differ from snapshot: {path}")
            restored.append(path)
    except Exception as exc:
        raise OSError(
            f"Deletion rollback incomplete; restored: {', '.join(map(str, restored))}") from exc


def delete_theme(context, plan, *, include_library=False) -> tuple:
    if not isinstance(plan, dict) or not isinstance(plan.get("_guard"), dict):
        raise ValueError("Invalid manager deletion plan")
    guard = plan["_guard"]
    modules = native_themes._blender_modules()
    if not _same_roots(context, modules, guard["user_root"], guard["native_roots"]):
        raise FileExistsError("Native theme roots changed since confirmation")
    libraries = tuple(
        _canonical(Path(path) / "themes")
        for _name, path in native_themes.configured_libraries(context))
    if libraries != guard["library_roots"]:
        raise FileExistsError("Configured asset libraries changed since confirmation")
    current_pair = native_themes.lookup_theme_pair(context, guard["source"])
    if guard["pair"] is None:
        if current_pair[2] is not None:
            raise FileExistsError("Theme ownership changed since confirmation")
    elif (current_pair[2] != guard["pair"][2]
          or current_pair[1]._ledger_bytes != guard["ledger_bytes"]):
        raise FileExistsError("Theme ownership changed since confirmation")
    if guard["pair"] is not None:
        expected_library_root = guard["library"].parent if guard["library"] else next(
            (path.parent for path in guard["pair"][3]
             if path != guard["preset"]), None)
        if (current_pair[0] is None
                or _canonical(Path(current_pair[0]) / "themes") != expected_library_root):
            raise FileExistsError("Paired asset library changed since confirmation")
    public_plan = tuple(
        (key, plan[key]) for key in ("preset_path", "library_path")
        if key in plan and (key == "preset_path" or guard["library"] is not None))
    if (public_plan != guard["public_plan"]
            or ("library_path" in plan and guard["library"] is None)):
        raise ValueError("Deletion plan changed since confirmation")
    preset = _canonical(Path(plan["preset_path"]))
    library = _canonical(Path(plan["library_path"])) if "library_path" in plan else None
    if preset != guard["preset"] or library != guard["library"]:
        raise ValueError("Deletion paths changed since confirmation")
    if include_library and not guard["library"]:
        raise ValueError("No verified paired library theme is available")
    pair_info = guard["pair"]
    if pair_info:
        _owner, store, pair, paths, _peer = pair_info
        if store.ledger_path != guard["ledger_path"]:
            raise ValueError("Pair ledger changed since confirmation")
        store._check_ledger()
        if store._ledger_bytes != guard["ledger_bytes"]:
            raise FileExistsError("Pair information changed; reload before deleting")
        if store.lookup_pair(guard["source"]) != pair:
            raise FileExistsError("Theme pair changed since confirmation")
        if store.pending_pair(pair["id"]) is not None:
            raise ValueError("Theme pair has pending save; explicitly resume it first")
        if tuple(paths) != store._paths(pair):
            raise FileExistsError("Paired theme paths changed since confirmation")
        for path, expected_bytes in (
                (guard["preset"], guard["preset_bytes"]),
                (guard["library"], guard["library_bytes"])):
            if path is not None:
                _reject_reparse_components(Path(os.path.abspath(os.fspath(path))))
                actual = path.read_bytes() if path.is_file() else None
                if actual != expected_bytes:
                    raise FileExistsError("Paired theme changed since confirmation")
        if include_library and not store.library_themes.is_dir():
            raise FileNotFoundError("Paired asset library is unavailable")
    expected = {preset: guard["preset_bytes"]}
    targets = [preset]
    if include_library and guard["library"] is not None:
        roots = guard["roots"]
        if roots[1] is None or not roots[1].is_dir():
            raise FileNotFoundError("Paired asset library is unavailable")
        expected[library] = guard["library_bytes"]
        if expected[library] is None:
            raise FileNotFoundError(f"Paired library theme is unavailable: {library}")
        targets.insert(0, library)
    if pair_info:
        if store.pending_pair(pair["id"]) is not None:
            raise ValueError("Theme pair has pending save; explicitly resume it first")
        prior_pairs = [dict(item) for item in store._pairs]
        prior_intents = [dict(item) for item in store._intents]
        prior_ledger = store._ledger_bytes
        _detach_pair(store, pair, guard["ledger_bytes"])
    try:
        delete_theme_files(tuple(targets), expected=expected)
    except Exception:
        rollback_errors = []
        try:
            _restore_deleted(tuple(targets), expected)
        except Exception as exc:
            rollback_errors.append(str(exc))
        if pair_info:
            try:
                if all(path.is_file() and path.read_bytes() == expected[path]
                       for path in targets):
                    store._persist(prior_pairs, prior_intents)
                else:
                    raise OSError("Pair metadata kept detached; deleted files were not fully restored")
            except Exception as exc:
                rollback_errors.append(str(exc))
        if rollback_errors:
            raise OSError(f"Theme deletion failed; rollback incomplete: {'; '.join(rollback_errors)}")
        raise
    deleted = tuple(map(str, targets))
    return deleted
