"""Side-effect-free planning and explicitly confirmed theme-library sync."""

from dataclasses import dataclass
from pathlib import Path

from .native_theme_files import _canonical, _reject_reparse_components, write_theme_files
from .theme_sync import _digest


@dataclass(frozen=True)
class SyncPlan:
    theme_count: int
    conflicts: tuple
    library_root: Path
    preset_root: Path
    store: object
    ledger_bytes: bytes | None
    manifest: dict
    actions: tuple
    skipped: int = 0


def _snapshot(root):
    result = {}
    _reject_reparse_components(Path(root))
    if not root.is_dir():
        if root.exists():
            raise NotADirectoryError(root)
        return result
    for path in root.iterdir():
        _reject_reparse_components(Path(path))
        if path.is_file() and path.suffix.casefold() == ".xml":
            if path.name.casefold() in result:
                raise ValueError("Theme filenames differ only by letter case")
            result[path.name.casefold()] = (path.name, path.read_bytes())
    return result


def _reserve(stem, suffix, library_names, preset_names):
    number = 0
    while True:
        tail = suffix if number == 0 else f"{suffix}_{number}"
        candidate = f"{stem}{tail}.xml"
        if candidate.casefold() not in library_names | preset_names:
            return candidate
        number += 1


def plan_library_sync(store, validate_xml):
    library_root = store.library_root
    library_themes = store.library_themes
    preset_root = store.preset_root
    _reject_reparse_components(Path(library_root))
    _reject_reparse_components(Path(preset_root))
    if not library_root.is_dir():
        raise FileNotFoundError(f"Selected asset library is unavailable: {library_root}")
    if not library_themes.is_dir() and library_themes.exists():
        raise NotADirectoryError(library_themes)
    if not preset_root.is_dir():
        raise FileNotFoundError(f"Blender user theme preset directory is unavailable: {preset_root}")
    store._check_ledger()
    library = _snapshot(library_themes)
    presets = _snapshot(preset_root)
    manifest = {
        "library": library,
        "preset": presets,
    }
    for entries in (library, presets):
        for _name, data in entries.values():
            validate_xml(data)
    actions, conflicts = [], []
    covered_library, covered_preset = set(), set()
    used_library, used_preset = set(library), set(presets)

    for pair in store._pairs:
        left, right = store._paths(pair)
        covered_library.add(left.name.casefold())
        covered_preset.add(right.name.casefold())
        left_data = library.get(left.name.casefold(), (None, None))[1]
        right_data = presets.get(right.name.casefold(), (None, None))[1]
        pending = store.pending_pair(pair["id"])
        hashes = {_digest(data) if data is not None else None
                  for data in (left_data, right_data)}
        if pending:
            if hashes - {None, pending["desired_sha256"], pending["base_sha256"]}:
                conflicts.append({"pair_id": pair["id"], "name": left.stem})
            if left_data is None and right_data is None:
                actions.append(("skip", pair))
                continue
            actions.append(("resume", pair, left_data, right_data))
            continue
        if left_data is None and right_data is None:
            actions.append(("skip", pair))
        else:
            if (left_data is not None and right_data is not None
                    and left_data != right_data
                    and pair["sha256"] not in hashes):
                conflicts.append({"pair_id": pair["id"], "name": left.stem})
            actions.append(("reconcile", pair, left_data, right_data, None))

    names = sorted(set(library) | set(presets))
    for key in names:
        left_entry = library.get(key) if key not in covered_library else None
        right_entry = presets.get(key) if key not in covered_preset else None
        if left_entry is None and right_entry is None:
            continue
        if left_entry and right_entry:
            left_name, left_data = left_entry
            right_name, right_data = right_entry
            validate_xml(left_data)
            validate_xml(right_data)
            if left_data == right_data:
                actions.append(("pair", left_name, right_name, left_data))
            else:
                lib_name = _reserve(
                    Path(right_name).stem, "_Blender", used_library, used_preset)
                used_library.add(lib_name.casefold())
                preset_name = _reserve(
                    Path(left_name).stem, "_Library", used_library, used_preset)
                used_preset.add(preset_name.casefold())
                actions.append(("collision", left_name, left_data, right_name, right_data,
                                lib_name, preset_name))
        else:
            name, data = left_entry or right_entry
            source_side = "library" if left_entry else "preset"
            target_names = used_preset if left_entry else used_library
            target_name = name
            if target_name.casefold() in target_names:
                target_name = _reserve(
                    Path(name).stem, "_Library" if left_entry else "_Blender",
                    used_library, used_preset)
            target_names.add(target_name.casefold())
            actions.append(("copy", source_side, name, target_name, data))
    count = sum(2 if action[0] == "collision" else 1
                for action in actions if action[0] != "skip")
    return SyncPlan(count, tuple(conflicts), library_root, preset_root, store,
                    store._read_ledger(), manifest, tuple(actions),
                    sum(action[0] == "skip" for action in actions))


def execute_library_sync(plan, *, choices=None):
    choices = choices or {}
    required = {item["pair_id"] for item in plan.conflicts}
    if set(choices) != required or any(
            choice not in {"library", "preset"} for choice in choices.values()):
        raise ValueError("Sync conflicts require explicit choices")
    store = plan.store
    _canonical(plan.library_root)
    _canonical(plan.preset_root)
    store._check_ledger()
    if (not plan.library_root.is_dir() or not plan.preset_root.is_dir()
            or store.library_root != plan.library_root
            or store.preset_root != plan.preset_root
            or store._read_ledger() != plan.ledger_bytes
            or _snapshot(plan.library_root / "themes") != plan.manifest["library"]
            or _snapshot(plan.preset_root) != plan.manifest["preset"]):
        raise FileExistsError("Theme library changed since Sync planning; plan again")
    completed = 0
    try:
        # Create only this child of the confirmed, still-available library root.
        _canonical(store.library_themes)
        store.library_themes.mkdir(exist_ok=True)
        for action in plan.actions:
            kind = action[0]
            if kind == "skip":
                continue
            if kind == "pair":
                _, library_name, preset_name, data = action
                store.pair_files(store.library_themes / library_name,
                                 store.preset_root / preset_name,
                                 expected_library=data, expected_preset=data)
            elif kind == "reconcile":
                _, pair, library_data, preset_data, _ = action
                selected = choices.get(pair["id"])
                store.reconcile_pair(
                    pair["id"], expected_library=library_data,
                    expected_preset=preset_data,
                    choice=selected)
            elif kind == "resume":
                _, pair, library_data, preset_data = action
                store.resume_pair(pair["id"], expected_library=library_data,
                                  expected_preset=preset_data,
                                  choice=choices.get(pair["id"]))
            elif kind == "copy":
                _, source_side, name, target_name, data = action
                source_root = store.library_themes if source_side == "library" else store.preset_root
                target_root = store.preset_root if source_side == "library" else store.library_themes
                source = store._path(source_root, name)
                target = store._path(target_root, target_name)
                if source.read_bytes() != data or target.exists():
                    raise FileExistsError(f"Theme changed since Sync planning: {name}")
                store.validate_xml(data)
                write_theme_files(data, (target,), expected={target: None})
                if source.read_bytes() != data or target.read_bytes() != data:
                    raise OSError(f"Theme copy verification failed: {target}")
                if source_side == "library":
                    store.pair_files(source, target, expected_library=data, expected_preset=data)
                else:
                    store.pair_files(target, source, expected_library=data, expected_preset=data)
            elif kind == "collision":
                _, library_name, library_data, preset_name, preset_data, new_library, new_preset = action
                library_source = store._path(store.library_themes, library_name)
                preset_source = store._path(store.preset_root, preset_name)
                library_copy = store._path(store.library_themes, new_library)
                preset_copy = store._path(store.preset_root, new_preset)
                if (library_source.read_bytes() != library_data
                        or preset_source.read_bytes() != preset_data
                        or library_copy.exists() or preset_copy.exists()):
                    raise FileExistsError("Theme collision changed since Sync planning")
                write_theme_files(preset_data, (library_copy,), expected={library_copy: None})
                store.pair_files(library_copy, preset_source,
                                 expected_library=preset_data, expected_preset=preset_data)
                write_theme_files(library_data, (preset_copy,), expected={preset_copy: None})
                store.pair_files(library_source, preset_copy,
                                  expected_library=library_data, expected_preset=library_data)
            completed += 2 if kind == "collision" else 1
    except Exception as exc:
        raise RuntimeError(f"Theme Sync stopped after {completed} completed items: {exc}") from exc
    pending = plan.skipped or any(store.pending_pair(pair["id"]) for pair in store._pairs)
    return {"status": "pending" if pending else "synced",
            "count": completed, "skipped": plan.skipped}
