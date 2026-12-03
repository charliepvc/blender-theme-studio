"""Blender-native theme XML and preset adapter."""

import importlib
import hashlib
import os
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from .native_theme_files import _canonical, _reject_reparse_components, delete_theme_files, rename_theme_file, theme_output_paths, validate_theme_name, write_theme_files
from .theme_sync import ThemePairs
from .theme_sync import _digest

THEME_SYNC_PROTOCOL = 1
_last_native_save_result = None


class ProtectedThemeCollision(PermissionError):
    """A matching built-in or extension preset cannot be overwritten."""

    def __init__(self, paths):
        self.paths = tuple(Path(path) for path in paths)
        super().__init__("Protected native theme collision: " + ", ".join(map(str, self.paths)))


def _blender_modules():
    return {
        "bpy": importlib.import_module("bpy"),
        "preset": importlib.import_module("bl_operators.presets"),
        "menu": importlib.import_module("bpy.types").USERPREF_MT_interface_theme_presets,
        "xml": importlib.import_module("_rna_xml"),
    }


def _roots(context, modules):
    user_path = modules["bpy"].utils.user_resource("SCRIPTS", path="presets/interface_theme", create=False)
    user_root = _canonical(Path(user_path)) if user_path else None
    roots = tuple(_canonical(Path(path)) for path in modules["bpy"].utils.preset_paths("interface_theme"))
    return user_root, roots


def theme_pair_store(context, library_path, *, create=False, allow_new=False):
    """Return root-bound pair store; read lookup never creates CONFIG storage."""
    modules = _blender_modules()
    user_root, _native_roots = _roots(context, modules)
    if user_root is not None:
        _reject_reparse_components(Path(os.path.abspath(os.fspath(user_root))))
    selected = next((path for _name, path in configured_libraries(context)
                    if os.path.normcase(os.path.realpath(path)) ==
                    os.path.normcase(os.path.realpath(library_path))), None)
    if selected is None:
        raise ValueError(f"Selected asset library is no longer configured: {library_path}")
    library_root = Path(selected)
    _reject_reparse_components(Path(os.path.abspath(os.fspath(library_root))))
    if create and not library_root.is_dir():
        raise FileNotFoundError(f"Selected asset library is unavailable: {library_root}")
    canonical_library = _canonical(library_root)
    pair_preset_root = user_root or modules["bpy"].utils.user_resource(
        "SCRIPTS", path="presets/interface_theme", create=False)
    if not pair_preset_root:
        scripts = modules["bpy"].utils.user_resource("SCRIPTS", create=False)
        pair_preset_root = Path(scripts) / "presets" / "interface_theme"
    pair_preset_root = _canonical(Path(pair_preset_root))
    identity = hashlib.sha256(
        (str(canonical_library) + "\0" + str(pair_preset_root)).encode("utf8")
    ).hexdigest()
    config = modules["bpy"].utils.user_resource(
        "CONFIG", path="theme_studio_manager", create=False)
    if not config:
        if not create:
            # Offline roots may use Blender's computed CONFIG path without creating it.
            base = modules["bpy"].utils.user_resource("CONFIG", create=False)
            if not base:
                return None
            config = str(Path(base) / "theme_studio_manager")
        else:
            base = modules["bpy"].utils.user_resource("CONFIG", create=False)
            if not base:
                raise OSError("Blender CONFIG storage is unavailable")
            config = str(Path(base) / "theme_studio_manager")
    config_path = Path(config)
    config_exists = config_path.is_dir()
    if create:
        _reject_reparse_components(Path(os.path.abspath(os.fspath(config_path))))
        _reject_reparse_components(Path(os.path.abspath(os.fspath(config_path.parent))))
        config_path.mkdir(parents=True, exist_ok=True)
    elif not config_exists and not allow_new:
        return None
    if config_exists:
        _reject_reparse_components(Path(os.path.abspath(os.fspath(config_path))))
    ledger_root = config_path / f"theme-pair-ledgers-{identity}"
    ledger_path = ledger_root / "pairs.json"
    if create:
        _reject_reparse_components(Path(os.path.abspath(os.fspath(config_path))))
        _reject_reparse_components(Path(os.path.abspath(os.fspath(ledger_root))))
        ledger_root.mkdir(parents=True, exist_ok=True)
    elif not ledger_path.exists() and not allow_new:
        return None
    return ThemePairs(ledger_path, canonical_library, pair_preset_root,
                      lambda data: _validate_xml_bytes(data, modules),
                      allow_new=allow_new)


def confirmed_theme_pairs(context):
    records = []
    for _name, library_path in configured_libraries(context):
        store = theme_pair_store(context, library_path, allow_new=True)
        if store is None:
            continue
        for pair in store._pairs:
            paths = store._paths(pair)
            records.append({"pair_id": pair["id"], "paths": tuple(map(str, paths))})
    return tuple(records)


def _library_sync_store(context, library_path):
    modules = _blender_modules()
    libraries = configured_libraries(context)
    selected = next((path for _, path in libraries
                     if os.path.normcase(os.path.realpath(path)) ==
                     os.path.normcase(os.path.realpath(library_path))), None)
    if selected is None:
        raise ValueError(f"Selected asset library is no longer configured: {library_path}")
    root = Path(selected)
    _reject_reparse_components(Path(os.path.abspath(os.fspath(root))))
    if not root.is_dir():
        raise FileNotFoundError(f"Selected asset library is unavailable: {root}")
    user_root, _native_roots = _roots(context, modules)
    if user_root is None or not user_root.is_dir():
        raise FileNotFoundError("Blender user theme preset directory is unavailable")
    store = theme_pair_store(context, selected, allow_new=True)
    if store is None:
        raise OSError("Blender CONFIG storage is unavailable")
    return store


def plan_library_sync(context, library_path):
    from .theme_sync_batch import plan_library_sync as _plan
    store = _library_sync_store(context, library_path)
    plan = _plan(store, lambda data: _validate_xml_bytes(data, _blender_modules()))
    _verify_sync_library_ownership(context, library_path, plan)
    return plan


def _verify_sync_library_ownership(context, library_path, plan):
    names = {name for name, _data in plan.manifest["preset"].values()}
    for action in plan.actions:
        if action[0] == "copy" and action[1] == "library":
            names.add(action[3])
        elif action[0] == "collision":
            names.add(action[6])
    selected = _canonical(Path(library_path))
    for name in names:
        owner, _store, pair = lookup_theme_pair(context, plan.preset_root / name)
        if pair is not None and _canonical(Path(owner)) != selected:
            raise ValueError(
                "A theme is synchronized with another library. Sync that library "
                "instead; existing theme links cannot be reassigned automatically.")


def execute_library_sync(context, library_path, plan, *, choices=None):
    from .theme_sync_batch import execute_library_sync as _execute
    current = _library_sync_store(context, library_path)
    if (current.library_root != plan.library_root
            or current.preset_root != plan.preset_root
            or current.ledger_path != plan.store.ledger_path):
        raise ValueError("Sync plan belongs to a different configured library")
    _verify_sync_library_ownership(context, library_path, plan)
    return _execute(plan, choices=choices)


def lookup_theme_pair(context, source_path):
    """Read matching pair metadata for a configured library; never mkdir."""
    source = Path(source_path)
    _reject_reparse_components(Path(os.path.abspath(os.fspath(source))))
    source = _canonical(source)
    matches = []
    user_root, _native_roots = _roots(context, _blender_modules())
    for _name, library_path in configured_libraries(context):
        theme_root = None
        try:
            selected = Path(library_path)
            _reject_reparse_components(Path(os.path.abspath(os.fspath(selected))))
            theme_root = _canonical(selected / "themes")
            allowed_source = source.parent == theme_root or (
                user_root is not None and source.parent == user_root)
            if not allowed_source:
                continue
            store = theme_pair_store(context, library_path, create=False)
            pair = store.lookup_pair(source) if store is not None else None
        except (FileNotFoundError, ValueError, OSError):
            # A malformed ledger must block this source, not become Save New.
            if (theme_root is not None and source.parent == theme_root) or (
                    user_root is not None and source.parent == user_root):
                raise
            continue
        if pair is not None:
            matches.append((library_path, store, pair))
    if len(matches) > 1:
        raise ValueError("Theme source belongs to multiple configured pair ledgers")
    if matches:
        return matches[0]
    return None, None, None


def configured_libraries(context):
    return [(library.name, library.path) for library in context.preferences.filepaths.asset_libraries]


def _normalized(name, modules):
    return validate_theme_name(name, modules["preset"].AddPresetBase.as_filename(name))


def _read(path):
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def _casefold_matches(directories, stem):
    matches = []
    for directory in directories:
        if not directory.is_dir():
            continue
        for path in directory.rglob("*"):
            _reject_reparse_components(Path(os.path.abspath(os.fspath(path))))
            if not path.is_file() or path.suffix.casefold() != ".xml":
                continue
            if path.stem.casefold() == stem.casefold():
                matches.append(_canonical(path))
    return tuple(dict.fromkeys(matches))


def plan_native_theme(context, name, library_path, *, pair_source=None):
    """Return {'paths': tuple, 'expected': dict}; expected maps old bytes or None.

    Only exact selected-library and user-preset files are writable. Any other
    casefold name match is protected. Planning performs no filesystem writes.
    """
    modules = _blender_modules()
    libraries = configured_libraries(context)
    source_raw = Path(pair_source) if pair_source is not None else None
    if source_raw is not None:
        _reject_reparse_components(Path(os.path.abspath(os.fspath(source_raw))))
        source_raw = _canonical(source_raw)
    stem = _normalized(name, modules)
    source_pair_store = None
    pair = None
    pair_store = None
    if pair_source is not None:
        pair_library, source_pair_store, pair = lookup_theme_pair(context, source_raw)
        if pair is None:
            raise ValueError("Source theme has no durable paired identity; save as new instead")
        if library_path and os.path.normcase(os.path.realpath(pair_library)) != os.path.normcase(os.path.realpath(library_path)):
            raise ValueError("Source theme belongs to a different asset library")
        library_path = pair_library
        pair_store = source_pair_store
    pending = False
    selected = None
    root = None
    if library_path:
        selected = next((path for _, path in libraries if os.path.normcase(os.path.realpath(path)) == os.path.normcase(os.path.realpath(library_path))), None)
        if selected is None:
            raise ValueError(f"Selected asset library is no longer configured: {library_path}")
        root = Path(selected)
        if not root.is_dir() and pair_source is None:
            raise FileNotFoundError(f"Selected asset library is unavailable: {root}")
        if root.is_dir() and not os.access(root, os.W_OK) and pair_source is None:
            raise PermissionError(f"Selected asset library is not writable: {root}")
    preset_root, native_roots = _roots(context, modules)
    if preset_root is None:
        scripts = modules["bpy"].utils.user_resource("SCRIPTS", create=False)
        if not scripts:
            scripts = os.environ.get("BLENDER_USER_SCRIPTS") or str(
                Path(modules["bpy"].utils.resource_path("USER")) / "scripts")
        preset_root = Path(scripts) / "presets" / "interface_theme"
    if pair_source is not None:
        paths = pair_store._paths(pair)
        source = source_raw
        if source not in paths or stem.casefold() != source.stem.casefold():
            raise ValueError("Updating keeps the original theme name")
        peer = paths[1] if source == paths[0] else paths[0]
        expected = {source: _read(source)}
        if peer.is_file():
            expected[peer] = _read(peer)
        else:
            pending = not peer.parent.is_dir()
            expected[peer] = pair_store.baseline_bytes(pair) if pending else None
            if pending and expected[peer] is None:
                raise ValueError("Offline paired update requires recorded baseline bytes")
        if expected[source] is None or _digest(expected[source]) != pair["sha256"]:
            raise ValueError("Paired source changed; explicitly confirm or resolve pending save")
        if peer.is_file() and (expected[peer] is None or _digest(expected[peer]) != pair["sha256"]):
            raise ValueError("Paired peer changed; explicitly confirm or resolve pending save")
        if pair_store.pending_pair(pair["id"]) is not None:
            raise ValueError("Pair has pending save; explicitly resume it first")
        return {"paths": paths, "expected": expected, "stem": stem, "pair": pair,
                "pair_store": pair_store, "pending": pending}
    paths = theme_output_paths(root, preset_root, stem)
    writable = {_canonical(path) for path in paths}
    library_matches = _casefold_matches((root / "themes",), stem) if root is not None and (root / "themes").is_dir() else ()
    if library_matches:
        preset_path = paths[-1]
        paths = tuple(dict.fromkeys((library_matches[0], *library_matches[1:], preset_path)))
    if root is not None and root.is_dir():
        writable.update(_canonical(path) for path in paths
                        if path.parent == _canonical(root / "themes"))
    protected = [path for path in _casefold_matches(native_roots, stem) if path not in writable]
    if protected:
        raise ProtectedThemeCollision(protected)
    for path in paths:
        _owner, _store, existing_pair = lookup_theme_pair(context, path)
        if existing_pair is not None:
            raise ValueError(
                "This theme is already synchronized. Use Update existing theme "
                "or choose a different name.")
    expected = {path: _read(path) for path in paths}
    directories = ((root / "themes", preset_root) if root is not None else (preset_root,))
    for directory in directories:
        if directory.exists() and not directory.is_dir():
            raise NotADirectoryError(directory)
    return {"paths": paths, "expected": expected, "stem": stem,
            "pair": pair, "pair_store": pair_store, "pending": pending}


def _serialize(context, modules):
    descriptor, filename = tempfile.mkstemp(suffix=".xml")
    os.close(descriptor)
    try:
        modules["xml"].xml_file_write(context, filename, modules["menu"].preset_xml_map)
        data = Path(filename).read_bytes()
        _validate_xml_bytes(data, modules)
        return data
    finally:
        Path(filename).unlink(missing_ok=True)


def _validate_xml_bytes(data, modules):
    upper = data.upper()
    if b"<!DOCTYPE" in upper or b"<!ENTITY" in upper:
        raise ValueError("Native theme XML document declarations are not allowed")
    try:
        root = ET.fromstring(data)
    except ET.ParseError as error:
        raise ValueError(f"Invalid native theme XML: {error}") from error
    if root.tag != "bpy" or len(root) != 2 or {child.tag for child in root} != {"Theme", "ThemeStyle"}:
        raise ValueError("Native theme XML must contain Theme and ThemeStyle roots")
    allowed = set(modules["menu"].preset_xml_secure_types)
    parents = {child: parent for parent in root.iter() for child in parent}
    def known_skipped_leaf(node):
        parent = parents.get(node)
        if len(node) != 0:
            return False
        if node.tag == "ThemePanelColors":
            return parent is not None and parent.tag == "panelcolors" and parents.get(parent) is not None and parents[parent].tag in {"ThemeSpaceGeneric", "ThemeSpaceGradient"}
        if node.tag == "ThemeAssetShelf":
            return parent is not None and parent.tag == "asset_shelf" and parents.get(parent) is not None and parents[parent].tag in {"ThemeView3D", "ThemeImageEditor"}
        return False

    # Blender's secure loader skips these unsupported theme leaves before reading attributes.
    if any(node.tag[0].isupper() and node.tag not in allowed and not known_skipped_leaf(node)
           for node in root.iter() if node is not root):
        raise ValueError("Native theme XML contains a type outside Blender's secure allow-list")


def _personal_preset_root(context, modules):
    user_path = modules["bpy"].utils.user_resource(
        "SCRIPTS", path="presets/interface_theme", create=False)
    if user_path:
        root = Path(user_path)
    else:
        scripts = modules["bpy"].utils.user_resource("SCRIPTS", create=False)
        if not scripts:
            user_root = modules["bpy"].utils.resource_path("USER")
            if not user_root:
                raise OSError("Blender user scripts directory is unavailable")
            scripts = str(Path(user_root) / "scripts")
        root = Path(scripts) / "presets" / "interface_theme"
    absolute = Path(os.path.abspath(os.fspath(root)))
    _reject_reparse_components(absolute)
    return _canonical(root)


def _external_xml_path(filepath):
    raw = Path(filepath)
    _reject_reparse_components(Path(os.path.abspath(os.fspath(raw))))
    path = _canonical(raw)
    if path.suffix.casefold() != ".xml" or not path.is_file():
        raise ValueError(f"Not a native theme XML file: {path}")
    return path


def import_theme_xml(context, filepath) -> str:
    """Copy validated external XML into a collision-free personal preset."""
    modules = _blender_modules()
    source = _external_xml_path(filepath)
    data = source.read_bytes()
    _validate_xml_bytes(data, modules)
    root = _personal_preset_root(context, modules)
    _reject_reparse_components(Path(os.path.abspath(os.fspath(root))))
    user_root, native_roots = _roots(context, modules)
    if any(root == protected or root.is_relative_to(protected)
           for protected in native_roots if protected != user_root):
        raise ValueError(f"Personal theme preset root is protected: {root}")
    if not root.exists():
        root.mkdir(parents=True, exist_ok=True)
        _reject_reparse_components(Path(os.path.abspath(os.fspath(root))))
    stem = _normalized(source.stem, modules)
    candidate_stem = stem
    number = 1
    while _casefold_matches((root, *native_roots), candidate_stem):
        candidate_stem = f"{stem}_{number}"
        number += 1
    destination = root / f"{candidate_stem}.xml"
    _reject_reparse_components(Path(os.path.abspath(os.fspath(destination))))
    write_theme_files(data, (destination,), expected={destination: None})
    return str(destination)


def _safe_export_path(filepath):
    raw = Path(filepath)
    _reject_reparse_components(Path(os.path.abspath(os.fspath(raw))))
    return _canonical(raw)


def _export_roots(context, modules):
    user_root, preset_roots = _roots(context, modules)
    managed = []
    for _name, library in configured_libraries(context):
        library_root = Path(library)
        _reject_reparse_components(Path(os.path.abspath(os.fspath(library_root))))
        managed.append(_canonical(library_root / "themes"))
    return user_root, preset_roots, tuple(managed)


def _validate_export_source(context, source_filepath, modules):
    source = _external_xml_path(source_filepath)
    user_root, preset_roots, managed_roots = _export_roots(context, modules)
    allowed = tuple(root for root in (user_root, *preset_roots, *managed_roots)
                    if root is not None)
    if not any(source.is_relative_to(root) for root in allowed):
        raise ValueError(f"Selected theme is outside allowed native roots: {source}")
    return source, preset_roots, managed_roots


def plan_selected_theme_export(context, source_filepath, destination_filepath, *,
                               source_digest) -> dict:
    """Capture source bytes and destination snapshot for confirmed external export."""
    modules = _blender_modules()
    source, preset_roots, managed_roots = _validate_export_source(
        context, source_filepath, modules)
    source_bytes = source.read_bytes()
    if not isinstance(source_digest, str) or _digest(source_bytes) != source_digest:
        raise FileExistsError("Selected theme changed since confirmation")
    _validate_xml_bytes(source_bytes, modules)
    destination = _safe_export_path(destination_filepath)
    if source == destination:
        raise ValueError("Export destination must differ from selected theme")
    personal_root = _personal_preset_root(context, modules)
    protected_roots = tuple(root for root in preset_roots if root is not None) + managed_roots + (personal_root,)
    if any(destination == root or destination.is_relative_to(root)
           for root in protected_roots):
        raise ValueError(f"Export destination is a managed or protected theme path: {destination}")
    if destination.suffix.casefold() != ".xml":
        raise ValueError(f"Not a native theme XML destination: {destination}")
    if not destination.parent.is_dir():
        raise FileNotFoundError(f"Output directory does not exist: {destination.parent}")
    expected_destination = _read(destination)
    return {
        "source": source,
        "source_bytes": source_bytes,
        "source_digest": source_digest,
        "destination": destination,
        "expected_destination": expected_destination,
    }


def export_selected_theme(context, plan) -> str:
    """Write captured selected-theme XML after rechecking source and target."""
    modules = _blender_modules()
    source, preset_roots, managed_roots = _validate_export_source(
        context, plan["source"], modules)
    destination = _safe_export_path(plan["destination"])
    if source == destination:
        raise ValueError("Export destination must differ from selected theme")
    if source != plan["source"] or source.read_bytes() != plan["source_bytes"]:
        raise FileExistsError("Selected theme changed since confirmation")
    if _digest(plan["source_bytes"]) != plan["source_digest"]:
        raise ValueError("Export plan source digest is invalid")
    _validate_xml_bytes(plan["source_bytes"], modules)
    personal_root = _personal_preset_root(context, modules)
    protected_roots = tuple(root for root in preset_roots if root is not None) + managed_roots + (personal_root,)
    if any(destination == root or destination.is_relative_to(root)
           for root in protected_roots):
        raise ValueError(f"Export destination is a managed or protected theme path: {destination}")
    if destination.suffix.casefold() != ".xml":
        raise ValueError(f"Not a native theme XML destination: {destination}")
    if not destination.parent.is_dir():
        raise FileNotFoundError(f"Output directory does not exist: {destination.parent}")
    write_theme_files(
        plan["source_bytes"], (destination,),
        expected={destination: plan["expected_destination"]})
    return str(destination)


def save_native_theme(context, name, library_path, *, expected, pair_source=None):
    global _last_native_save_result
    _last_native_save_result = None
    modules = _blender_modules()
    if pair_source is None:
        plan = plan_native_theme(context, name, library_path)
    else:
        plan = plan_native_theme(context, name, library_path, pair_source=pair_source)
    if expected is None:
        raise ValueError("Explicit expected-byte map is required")
    paths = plan["paths"]
    library_theme_dir = None
    if not library_path or plan["pair"] is not None:
        user_resource = modules["bpy"].utils.user_resource(
            "SCRIPTS", path="presets/interface_theme", create=False)
        user_theme_dir = (_canonical(Path(user_resource)) if user_resource
                          else paths[-1].parent)
    if plan["pair"] is not None:
        selected = next((path for _, path in configured_libraries(context)
                         if os.path.normcase(os.path.realpath(path)) ==
                         os.path.normcase(os.path.realpath(plan["pair_store"].library_root))), None)
        if selected is None:
            raise ValueError("Paired asset library is no longer configured")
        library_theme_dir = _canonical(Path(selected) / "themes")
    if library_path and plan["pair"] is None:
        selected = next((path for _, path in configured_libraries(context) if os.path.normcase(os.path.realpath(path)) == os.path.normcase(os.path.realpath(library_path))), None)
        if selected is None:
            raise ValueError(f"Selected asset library is no longer configured: {library_path}")
        library_theme_dir = _canonical(Path(selected) / "themes")
        user_resource = modules["bpy"].utils.user_resource("SCRIPTS", path="presets/interface_theme", create=False)
        user_theme_dir = _canonical(Path(user_resource)) if user_resource else paths[-1].parent
        if plan["pair"] is None and (
                (library_theme_dir is not None and library_theme_dir not in [path.parent for path in paths]) or
                (library_theme_dir is None and (len(paths) != 1 or paths[-1].parent != user_theme_dir))):
            raise FileExistsError("Native theme destinations changed since planning; confirm again")
    elif library_path:
        selected = next((path for _, path in configured_libraries(context)
                         if os.path.normcase(os.path.realpath(path)) ==
                         os.path.normcase(os.path.realpath(library_path))), None)
        if selected is None:
            raise ValueError(f"Selected asset library is no longer configured: {library_path}")
        library_theme_dir = _canonical(Path(selected) / "themes")
    if set(expected) != set(plan["paths"]):
        raise ValueError("Expected-byte map must match planned theme paths")
    paired_paths = set(plan["pair_store"]._paths(plan["pair"])) if plan["pair"] else set()
    if any(_read(path) != expected[path] for path in paths
           if not (plan["pending"] and path in paired_paths and not path.parent.is_dir())):
        raise FileExistsError("Native theme destinations changed since planning; confirm again")
    data = _serialize(context, modules)
    if plan["pair"] is not None:
        pair = plan["pair"]
        source = _canonical(Path(pair_source))
        peer = paths[1] if source == paths[0] else paths[0]
        if plan["pending"] and not peer.parent.is_dir():
            _reject_reparse_components(Path(os.path.abspath(os.fspath(peer.parent.parent))))
            if (_read(source) != expected[source]
                    or plan["pair_store"]._read_ledger() != plan["pair_store"]._ledger_bytes):
                raise FileExistsError("Paired save source or ledger changed since planning")
        elif plan["pending"] and peer.parent.is_dir():
            refreshed = plan_native_theme(context, name, library_path, pair_source=pair_source)
            if refreshed["expected"] != expected:
                raise FileExistsError("Paired theme changed since planning; confirm again")
        result = plan["pair_store"].save_pair(
            pair["id"], source, data,
            expected_source=expected[source], expected_peer=expected[peer])
        plan["result"] = result
    else:
        library_theme_dir = (_canonical(Path(library_path) / "themes")
                             if library_path else None)
        for path in paths:
            if library_theme_dir is not None and path.parent == library_theme_dir:
                if not path.parent.is_dir():
                    path.parent.mkdir(parents=True, exist_ok=True)
            elif not path.parent.is_dir():
                if path.parent == user_theme_dir:
                    path.parent.mkdir(parents=True, exist_ok=True)
                else:
                    raise FileNotFoundError(f"Blender user theme preset directory is unavailable: {path.parent}")
        write_theme_files(data, paths, expected=expected)
        if library_theme_dir is not None and any(path.parent == library_theme_dir for path in paths):
            try:
                store = theme_pair_store(context, library_path, create=True)
                library_file = next(path for path in paths if path.parent == library_theme_dir)
                preset_file = next(path for path in paths if path.parent == user_theme_dir)
                store.pair_files(library_file, preset_file,
                                 expected_library=data, expected_preset=data)
                plan["result"] = {"status": "synced"}
            except Exception as exc:
                raise OSError("Theme files saved; durable pair identity could not be recorded") from exc
    _last_native_save_result = plan.get("result", {"status": "saved"})
    source_path = _canonical(Path(pair_source)) if pair_source is not None else paths[-1]
    if source_path.parent == user_theme_dir:
        context.preferences.themes[0].filepath = str(source_path)
    return tuple(map(str, paths))


def export_native_theme(context, filepath, *, expected):
    modules = _blender_modules()
    path = _canonical(Path(filepath))
    user_root, preset_roots = _roots(context, modules)
    if any(root != user_root and path.is_relative_to(root) for root in preset_roots):
        raise ProtectedThemeCollision((path,))
    if path not in expected:
        raise ValueError("Expected-byte map must include export destination")
    data = _serialize(context, modules)
    if path.parent.exists() is False:
        raise FileNotFoundError(f"Output directory does not exist: {path.parent}")
    write_theme_files(data, (path,), expected=expected)


def _preset_roots(context, modules):
    _, preset_roots = _roots(context, modules)
    return preset_roots


def native_theme_presets():
    modules = _blender_modules()
    context = modules["bpy"].context
    roots = _preset_roots(context, modules)
    library_roots = tuple(Path(path).resolve() / "themes"
                          for _name, path in configured_libraries(context))
    user_path = modules["bpy"].utils.user_resource("SCRIPTS", path="presets/interface_theme", create=False)
    user_root = Path(user_path).resolve() if user_path else None
    found = []
    seen = set()
    for root in (*roots, *library_roots):
        if not root.is_dir():
            continue
        for path in root.rglob("*"):
            if not path.is_file() or path.suffix.casefold() != ".xml":
                continue
            resolved = path.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            try:
                validate_native_preset(str(resolved))
            except (OSError, ValueError):
                continue
            found.append((path.stem, str(resolved), user_root is not None and resolved.parent.resolve() == user_root))
    return sorted(found, key=lambda item: (item[0].casefold(), item[1]))


def _resolved_preset(filepath, modules):
    path = Path(filepath).resolve(strict=True)
    context = modules["bpy"].context
    roots = tuple(root.resolve() for root in _preset_roots(context, modules) if root.exists())
    library_roots = tuple((Path(library).resolve() / "themes").resolve()
                          for _name, library in configured_libraries(context))
    roots += tuple(root for root in library_roots if root.is_dir())
    if not any(path.is_relative_to(root) for root in roots):
        raise ValueError(f"Theme preset is outside native preset roots: {path}")
    if path.suffix.casefold() != ".xml":
        raise ValueError(f"Not a native theme XML preset: {path}")
    return path


def validate_native_preset(filepath):
    modules = _blender_modules()
    path = _resolved_preset(filepath, modules)
    _validate_xml_bytes(path.read_bytes(), modules)


def plan_native_theme_deletion(context, filepath):
    """Plan deletion of user preset and any unique byte-identical library copy."""
    modules = _blender_modules()
    _reject_reparse_components(Path(os.path.abspath(os.fspath(filepath))))
    source = _canonical(Path(filepath))
    preset_root, preset_roots = _roots(context, modules)
    if preset_root is None or source.parent != preset_root or not source.is_file():
        raise ValueError(f"Only a user theme preset can be deleted: {source}")
    if source.suffix.casefold() != ".xml":
        raise ValueError(f"Not a native theme XML preset: {source}")
    if any(source.is_relative_to(root) for root in preset_roots if root != preset_root):
        raise ValueError(f"Only a user theme preset can be deleted: {source}")
    libraries = configured_libraries(context)
    directories = []
    for _, library in libraries:
        library_root = Path(library)
        _reject_reparse_components(Path(os.path.abspath(os.fspath(library_root))))
        directory = library_root / "themes"
        _reject_reparse_components(Path(os.path.abspath(os.fspath(directory))))
        directories.append(directory)
    expected_bytes = source.read_bytes()
    candidates = []
    unverified = []
    for directory in directories:
        if not directory.is_dir():
            continue
        matches = _casefold_matches((directory,), source.stem)
        for match in matches:
            if match.read_bytes() == expected_bytes:
                candidates.append(match)
            else:
                unverified.append(match)
    unique_candidates = tuple(dict.fromkeys(candidates))
    paired = unique_candidates if len(unique_candidates) == 1 and not unverified else ()
    if len(unique_candidates) > 1 or (unique_candidates and unverified):
        unverified.extend(unique_candidates)
    paths = (source, *paired)
    return {"paths": paths, "expected": {path: expected_bytes for path in paths},
            "paired": paired, "unverified_paths": tuple(dict.fromkeys(unverified))}


def delete_native_theme(context, filepath, *, expected):
    plan = plan_native_theme_deletion(context, filepath)
    if expected is None or set(expected) != set(plan["paths"]):
        raise ValueError("Expected-byte map must match planned theme deletion paths")
    if any(expected[path] != plan["expected"][path] for path in plan["paths"]):
        raise FileExistsError("Native theme files changed since confirmation; confirm again")
    return tuple(map(str, delete_theme_files(plan["paths"], expected=expected)))


def rename_native_theme(context, filepath, new_name, *, expected_bytes) -> str:
    modules = _blender_modules()
    raw_source = Path(filepath)
    _reject_reparse_components(Path(os.path.abspath(os.fspath(raw_source))))
    source = _canonical(raw_source)
    user_root, preset_roots = _roots(context, modules)
    if user_root is None or source.parent != user_root or not source.is_file():
        raise ValueError(f"Only a user theme preset can be renamed: {source}")
    if source.suffix.casefold() != ".xml":
        raise ValueError(f"Not a native theme XML preset: {source}")
    if any(source.is_relative_to(root) for root in preset_roots if root != user_root):
        raise ValueError(f"Only a user theme preset can be renamed: {source}")
    stem = _normalized(new_name, modules)
    renamed = rename_theme_file(source, stem, expected_bytes=expected_bytes)
    for theme in context.preferences.themes:
        if theme.filepath:
            try:
                active_path = Path(os.path.abspath(os.fspath(theme.filepath))).resolve(strict=False)
            except (OSError, RuntimeError, ValueError, TypeError):
                continue
            if os.path.normcase(os.fspath(active_path)) == os.path.normcase(os.fspath(source)):
                theme.filepath = str(renamed)
    return str(renamed)


def _snapshot(context, modules):
    data = _serialize(context, modules)
    themes = context.preferences.themes
    return data, tuple(theme.filepath for theme in themes)


def _restore(context, modules, snapshot):
    data, filepaths = snapshot
    descriptor, filename = tempfile.mkstemp(suffix=".xml")
    os.close(descriptor)
    try:
        Path(filename).write_bytes(data)
        _execute_preset(modules, filename)
        if _serialize(context, modules) != data:
            raise RuntimeError("Restored native appearance does not match recovery snapshot")
        for theme, filepath in zip(context.preferences.themes, filepaths):
            theme.filepath = filepath
    except Exception as error:
        raise RuntimeError(f"Native recovery snapshot retained at: {filename}; {error}") from error
    else:
        Path(filename).unlink(missing_ok=True)


def apply_native_theme(context, filepath):
    modules = _blender_modules()
    path = _resolved_preset(filepath, modules)
    _validate_xml_bytes(path.read_bytes(), modules)
    snapshot = _snapshot(context, modules)
    try:
        _execute_preset(modules, str(path))
        if not any(theme.filepath == str(path) for theme in context.preferences.themes):
            raise RuntimeError("Blender did not update active theme preset metadata")
    except Exception as error:
        try:
            _restore(context, modules, snapshot)
        except Exception as rollback_error:
            raise RuntimeError(f"Native theme apply failed: {error}; rollback failed: {rollback_error}") from error
        raise RuntimeError(f"Native theme apply failed and prior appearance was restored: {error}") from error


def _execute_preset(modules, filepath):
    result = modules["bpy"].ops.script.execute_preset(filepath=filepath, menu_idname="USERPREF_MT_interface_theme_presets")
    if "CANCELLED" in result:
        raise RuntimeError("Blender cancelled native theme preset execution")
