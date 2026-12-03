"""Root-bound explicit theme pairs and resumable per-pair save intent.

Caller supplies roots and Blender's XML validator. This module never scans,
creates theme roots, imports bpy, or chooses a conflict winner by timestamp.
"""

from copy import deepcopy
import base64
import binascii
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import uuid

from .native_theme_files import (
    _canonical,
    _reject_reparse_components,
    validate_theme_name,
    write_theme_files,
)

_MAX_XML = 16 * 1024 * 1024


def _digest(content):
    return hashlib.sha256(content).hexdigest()


def _filename(name):
    if not isinstance(name, str) or Path(name).name != name or not name.casefold().endswith(".xml"):
        raise ValueError("Invalid paired theme filename")
    validate_theme_name(name[:-4], name[:-4])
    return name


class ThemePairs:
    """Persist explicit pairs; ledger operations use byte-CAS, not a lock.

    Either configured theme root may be offline; no missing root is recreated.
    Atomic
    ledger replacement does not promise cross-process locking or power-loss safety.
    """

    def __init__(self, ledger_path, library_root, preset_root, validate_xml, *, allow_new=False):
        if not callable(validate_xml):
            raise TypeError("An XML validator is required")
        self.library_root = _canonical(Path(library_root))
        self.library_themes = self.library_root / "themes"
        _reject_reparse_components(Path(os.path.abspath(os.fspath(self.library_themes))))
        if self.library_themes.exists() and not self.library_themes.is_dir():
            raise NotADirectoryError(self.library_themes)
        raw_preset = Path(preset_root)
        _reject_reparse_components(Path(os.path.abspath(os.fspath(raw_preset))))
        self.preset_root = _canonical(raw_preset)
        if self.preset_root.exists() and not self.preset_root.is_dir():
            raise NotADirectoryError(self.preset_root)
        if (self.library_themes == self.preset_root
                or self.library_themes in self.preset_root.parents
                or self.preset_root in self.library_themes.parents):
            raise ValueError("Pair locations must not overlap")
        self.ledger_path = Path(ledger_path)
        _reject_reparse_components(Path(os.path.abspath(os.fspath(self.ledger_path))))
        self.ledger_path = _canonical(self.ledger_path)
        if any(root == self.ledger_path or root in self.ledger_path.parents
               for root in (self.library_themes, self.preset_root)):
            raise ValueError("Pair ledger must be outside theme directories")
        _reject_reparse_components(Path(os.path.abspath(os.fspath(self.ledger_path.parent))))
        if not self.ledger_path.parent.is_dir() and not allow_new:
            raise FileNotFoundError(f"Ledger parent unavailable: {self.ledger_path.parent}")
        self.validate_xml = validate_xml
        self._ledger_bytes = self._read_ledger()
        self._document = self._decode(self._ledger_bytes, validate_xml) if self._ledger_bytes is not None else {
            "version": 1, "library_root": str(self.library_root),
            "preset_root": str(self.preset_root), "pairs": [], "intents": [],
        }
        self._pairs = self._document["pairs"]
        self._intents = self._document["intents"]
        self._check_roots()
        for intent in self._intents:
            self._desired(intent)

    def _read_ledger(self):
        _reject_reparse_components(Path(os.path.abspath(os.fspath(self.ledger_path))))
        try:
            return self.ledger_path.read_bytes()
        except FileNotFoundError:
            return None

    def _check_roots(self, *, require_both=False):
        for root in (self.library_root, self.library_themes, self.preset_root):
            _reject_reparse_components(Path(os.path.abspath(os.fspath(root))))
            if root.exists() and not root.is_dir():
                raise NotADirectoryError(root)
            if require_both and not root.is_dir():
                raise FileNotFoundError(f"Theme location unavailable: {root}")

    def _check_ledger(self):
        if self._read_ledger() != self._ledger_bytes:
            raise FileExistsError("Pair information changed; reload before saving")

    def _path(self, root, filename):
        path = _canonical(root / _filename(filename))
        if path.parent != root:
            raise ValueError("Paired theme is outside its authorized location")
        _reject_reparse_components(Path(os.path.abspath(os.fspath(path))))
        return path

    def _paths(self, pair):
        return (self._path(self.library_themes, pair["library"]),
                self._path(self.preset_root, pair["preset"]))

    def _decode(self, content, validate_xml):
        try:
            document = json.loads(content.decode("utf8"))
        except (ValueError, UnicodeError) as exc:
            raise ValueError("Invalid pair information") from exc
        if (not isinstance(document, dict)
                or type(document.get("version")) is not int or document["version"] != 1
                or document.get("library_root") != str(self.library_root)
                or document.get("preset_root") != str(self.preset_root)
                or not isinstance(document.get("pairs"), list)
                or not isinstance(document.get("intents", []), list)):
            raise ValueError("Invalid or mismatched pair information")
        pairs = document["pairs"]
        intents = document.get("intents", [])
        pair_ids, aliases = set(), set()
        for pair in pairs:
            if (not isinstance(pair, dict) or not isinstance(pair.get("id"), str)
                    or not pair["id"] or pair["id"] in pair_ids
                    or not isinstance(pair.get("sha256"), str)
                    or re.fullmatch(r"[0-9a-f]{64}", pair["sha256"]) is None
                    or "library" not in pair or "preset" not in pair):
                raise ValueError("Invalid pair record")
            paths = self._paths(pair)
            if any(path in aliases for path in paths):
                raise ValueError("Duplicate paired theme path")
            pair_ids.add(pair["id"])
            aliases.update(paths)
        intent_ids = set()
        for intent in intents:
            if (not isinstance(intent, dict) or intent.get("version") != 1
                    or not isinstance(intent.get("pair_id"), str)
                    or intent["pair_id"] not in pair_ids
                    or intent["pair_id"] in intent_ids
                    or not isinstance(intent.get("desired_b64"), str)
                    or not isinstance(intent.get("desired_sha256"), str)
                    or re.fullmatch(r"[0-9a-f]{64}", intent["desired_sha256"]) is None
                    or not isinstance(intent.get("base_sha256"), str)
                    or re.fullmatch(r"[0-9a-f]{64}", intent["base_sha256"]) is None
                    or not isinstance(intent.get("before"), dict)
                    or set(intent["before"]) != {"library", "preset"}
                    or any(value is not None and (
                        not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None)
                           for value in intent["before"].values())):
                raise ValueError("Invalid pending pair intent")
            try:
                desired = base64.b64decode(intent["desired_b64"], validate=True)
            except (ValueError, binascii.Error) as exc:
                raise ValueError("Invalid pending XML payload") from exc
            if (not desired or len(desired) > _MAX_XML
                    or _digest(desired) != intent["desired_sha256"]):
                raise ValueError("Pending XML payload hash or size is invalid")
            if intent["base_sha256"] != next(
                    pair["sha256"] for pair in pairs if pair["id"] == intent["pair_id"]):
                raise ValueError("Pending intent baseline does not match pair")
            intent_ids.add(intent["pair_id"])
        # The caller's Blender-native validator checks schema and secure XML semantics.
        for intent in intents:
            desired = base64.b64decode(intent["desired_b64"], validate=True)
            validate_xml(desired)
        document["intents"] = intents
        return document

    def _persist(self, pairs, intents):
        self._check_ledger()
        self._decode(
            (json.dumps({"version": 1, "library_root": str(self.library_root),
                         "preset_root": str(self.preset_root), "pairs": pairs,
                         "intents": intents})).encode("utf8"), self.validate_xml)
        document = {
            "version": 1, "library_root": str(self.library_root),
            "preset_root": str(self.preset_root), "pairs": pairs, "intents": intents,
        }
        content = (json.dumps(document, sort_keys=True, indent=2) + "\n").encode("utf8")
        _reject_reparse_components(Path(os.path.abspath(os.fspath(self.ledger_path.parent))))
        if not self.ledger_path.parent.is_dir():
            _reject_reparse_components(Path(os.path.abspath(os.fspath(self.ledger_path.parent))))
            self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
        staged = None
        try:
            with tempfile.NamedTemporaryFile(
                    "wb", dir=self.ledger_path.parent,
                    prefix=f".{self.ledger_path.name}.", suffix=".tmp",
                    delete=False) as stream:
                staged = Path(stream.name)
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            self._check_ledger()
            os.replace(staged, self.ledger_path)
        finally:
            if staged is not None:
                staged.unlink(missing_ok=True)
        self._ledger_bytes = content
        self._document = document
        self._pairs = deepcopy(pairs)
        self._intents = deepcopy(intents)

    @staticmethod
    def _verify(path, expected):
        if not isinstance(expected, bytes):
            raise ValueError("Confirmed source bytes are required")
        if not path.is_file() or path.read_bytes() != expected:
            raise FileExistsError(f"Theme changed since confirmation: {path.name}")

    def lookup_pair(self, source_path):
        """Return a detached known-pair record, or None."""
        source = _canonical(Path(source_path))
        for pair in self._pairs:
            if source in self._paths(pair):
                return deepcopy(pair)
        return None

    def _pair(self, pair_id):
        pair = next((item for item in self._pairs if item["id"] == pair_id), None)
        if pair is None:
            raise ValueError("Unknown theme pair")
        return pair

    def pair_files(self, library_path, preset_path, *, expected_library, expected_preset):
        """Explicitly pair two byte-identical files; requires both roots online."""
        self._check_roots(require_both=True)
        self._check_ledger()
        library_path, preset_path = _canonical(Path(library_path)), _canonical(Path(preset_path))
        if library_path.parent != self.library_themes or preset_path.parent != self.preset_root:
            raise ValueError("Pair files must belong to their authorized locations")
        _filename(library_path.name)
        _filename(preset_path.name)
        self._verify(library_path, expected_library)
        self._verify(preset_path, expected_preset)
        if expected_library != expected_preset:
            raise ValueError("Only matching confirmed files can be paired")
        self.validate_xml(expected_library)
        left, right = self.lookup_pair(library_path), self.lookup_pair(preset_path)
        if left != right:
            raise ValueError("A file already belongs to a different pair")
        if left is not None and self.pending_pair(left["id"]) is not None:
            raise ValueError("Pair has pending save; explicitly resume it first")
        pair = {"id": left["id"] if left else uuid.uuid4().hex,
                "library": library_path.name, "preset": preset_path.name,
                "sha256": _digest(expected_library)}
        pairs = [deepcopy(item) for item in self._pairs if item["id"] != pair["id"]]
        pairs.append(pair)
        intents = [deepcopy(item) for item in self._intents if item["pair_id"] != pair["id"]]
        self._persist(pairs, intents)
        return deepcopy(pair)

    def reconcile_pair(self, pair_id, *, expected_library, expected_preset, choice=None):
        """Reconcile a known pair after explicit byte confirmation."""
        self._check_roots(require_both=True)
        self._check_ledger()
        pair = self._pair(pair_id)
        paths = self._paths(pair)
        expected = {"library": expected_library, "preset": expected_preset}
        for side, path in zip(("library", "preset"), paths):
            data = expected[side]
            if data is not None and not isinstance(data, bytes):
                raise ValueError("Sync expectations must be bytes or None")
            if (path.read_bytes() if path.is_file() else None) != data:
                raise FileExistsError("Theme changed since Sync confirmation")
            if data is not None:
                self.validate_xml(data)
        if self.pending_pair(pair_id):
            return self.resume_pair(
                pair_id, expected_library=expected_library,
                expected_preset=expected_preset, choice=choice)
        if expected_library is None and expected_preset is None:
            raise ValueError("Both theme copies are missing")
        library_hash = _digest(expected_library) if expected_library is not None else None
        preset_hash = _digest(expected_preset) if expected_preset is not None else None
        baseline = pair["sha256"]
        if library_hash == preset_hash:
            if choice is not None:
                raise ValueError("No conflict requires a choice")
            if library_hash == baseline:
                return {"status": "synced", "pair_id": pair_id, "recovery": ()}
            pairs = deepcopy(self._pairs)
            next(item for item in pairs if item["id"] == pair_id)["sha256"] = library_hash
            self._persist(pairs, deepcopy(self._intents))
            return {"status": "synced", "pair_id": pair_id, "recovery": ()}
        conflict = (library_hash is not None and preset_hash is not None
                    and library_hash != baseline and preset_hash != baseline)
        if conflict:
            if choice not in {"library", "preset"}:
                raise ValueError("Both paired themes changed; choose library or preset")
            winner = choice
        else:
            if choice is not None:
                raise ValueError("No conflict requires a choice")
            winner = ("preset" if expected_library is None or library_hash == baseline
                      else "library")
            if expected_preset is None:
                winner = "library"
        desired = expected[winner]
        self._set_intent(pair, self._make_intent(pair, desired, expected))
        return self.resume_pair(
            pair_id, expected_library=expected_library, expected_preset=expected_preset,
            choice=winner if conflict else None)

    def pending_pair(self, pair_id):
        """Return detached pending-intent summary without filesystem writes."""
        intent = next((item for item in self._intents if item["pair_id"] == pair_id), None)
        if intent is None:
            return None
        return {"pair_id": pair_id, "desired_sha256": intent["desired_sha256"],
                "base_sha256": intent["base_sha256"], "before": deepcopy(intent["before"])}

    def baseline_bytes(self, pair):
        """Return bytes from the currently available side matching pair baseline."""
        for side, filename in (("library", pair["library"]), ("preset", pair["preset"])):
            root = self.library_themes if side == "library" else self.preset_root
            source = self._path(root, filename)
            if source.is_file():
                data = source.read_bytes()
                if _digest(data) == pair["sha256"]:
                    return data
        return None

    def _make_intent(self, pair, desired, before):
        return {
            "version": 1, "pair_id": pair["id"],
            "desired_b64": base64.b64encode(desired).decode("ascii"),
            "desired_sha256": _digest(desired), "base_sha256": pair["sha256"],
            "before": {side: _digest(data) if data is not None else None
                       for side, data in before.items()},
        }

    def _desired(self, intent):
        data = base64.b64decode(intent["desired_b64"], validate=True)
        if len(data) > _MAX_XML or _digest(data) != intent["desired_sha256"]:
            raise ValueError("Pending XML payload is invalid")
        self.validate_xml(data)
        return data

    def _set_intent(self, pair, intent):
        intents = [deepcopy(item) for item in self._intents if item["pair_id"] != pair["id"]]
        intents.append(intent)
        self._persist(deepcopy(self._pairs), intents)

    def _finish_intent(self, pair, desired):
        pairs = deepcopy(self._pairs)
        for item in pairs:
            if item["id"] == pair["id"]:
                item["sha256"] = _digest(desired)
        intents = [deepcopy(item) for item in self._intents if item["pair_id"] != pair["id"]]
        self._persist(pairs, intents)

    def save_pair(self, pair_id, source_path, xml, *, expected_source, expected_peer):
        """Save online or source-only offline; intent persists before XML writes.

        A pending save blocks another save. Offline save requires source equal
        recorded baseline and expected_peer equal that baseline snapshot.
        """
        self._check_ledger()
        pair = self._pair(pair_id)
        if any(item["pair_id"] == pair_id for item in self._intents):
            raise ValueError("Pair has pending save; explicitly resume it first")
        self._check_roots()
        paths = self._paths(pair)
        source = _canonical(Path(source_path))
        if source not in paths:
            raise ValueError("Source is not a member of this theme pair")
        source_side = "library" if source == paths[0] else "preset"
        peer = paths[1] if source_side == "library" else paths[0]
        self._verify(source, expected_source)
        if not isinstance(expected_peer, bytes):
            raise ValueError("Expected peer bytes must match the recorded pair baseline")
        if _digest(expected_peer) != pair["sha256"]:
            raise ValueError("Theme copies changed; explicitly confirm the pair again")
        online = self.preset_root.is_dir() and self.library_themes.is_dir()
        if online:
            self._verify(peer, expected_peer)
        elif _digest(expected_source) != pair["sha256"]:
            raise FileExistsError("Offline save requires unchanged baseline source bytes")
        if _digest(expected_source) != pair["sha256"]:
            raise ValueError("Theme copies changed; explicitly confirm the pair again")
        if not isinstance(xml, bytes) or not xml or len(xml) > _MAX_XML:
            raise ValueError("Theme XML must be nonempty bytes within size limit")
        self.validate_xml(xml)
        before = {"library": expected_source if source_side == "library" else expected_peer,
                  "preset": expected_peer if source_side == "library" else expected_source}
        intent = self._make_intent(pair, xml, before)
        self._set_intent(pair, intent)
        if online:
            write_theme_files(xml, paths, expected={source: expected_source, peer: expected_peer})
        else:
            write_theme_files(xml, (source,), expected={source: expected_source})
        if online:
            try:
                self._finish_intent(pair, xml)
            except Exception as exc:
                raise OSError("Theme files saved; pending intent remains for explicit recovery") from exc
            return {"status": "synced", "pair_id": pair_id}
        return {"status": "pending", "pair_id": pair_id}

    def _backup(self, path, content):
        recovery = self.ledger_path.parent / "theme-pair-recovery"
        _reject_reparse_components(Path(os.path.abspath(os.fspath(recovery))))
        recovery.mkdir(exist_ok=True)
        target = recovery / f"{path.name}.{uuid.uuid4().hex}.bak"
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        descriptor = os.open(target, flags, 0o600)
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
        except BaseException:
            target.unlink(missing_ok=True)
            raise
        if target.read_bytes() != content:
            raise OSError(f"Recovery copy verification failed: {target}")
        return target

    def resume_pair(self, pair_id, *, expected_library, expected_preset, choice=None):
        """Explicitly resume pending save after rechecking consented bytes.

        Divergent bytes require ``choice='library'`` or ``choice='preset'``;
        old values are retained in the CONFIG recovery directory first.
        """
        self._check_roots(require_both=True)
        self._check_ledger()
        pair = self._pair(pair_id)
        intent = next((item for item in self._intents if item["pair_id"] == pair_id), None)
        if intent is None:
            raise ValueError("Theme pair has no pending save")
        if (expected_library is None and expected_preset is None):
            raise ValueError("At least one existing theme file is required")
        library, preset = self._paths(pair)
        expected = {"library": expected_library, "preset": expected_preset}
        for side, path in (("library", library), ("preset", preset)):
            if expected[side] is not None and not isinstance(expected[side], bytes):
                raise ValueError("Resume expectations must be bytes or None")
            actual = path.read_bytes() if path.is_file() else None
            if actual != expected[side]:
                raise FileExistsError(f"Theme changed since resume preview: {path.name}")
        desired = self._desired(intent)
        desired_hash = intent["desired_sha256"]
        base_hash = intent["base_sha256"]
        hashes = {side: _digest(data) if data is not None else None
                  for side, data in expected.items()}
        acceptable = {None, base_hash, desired_hash}
        external = any(value not in acceptable for value in hashes.values())
        if hashes["library"] == desired_hash and hashes["preset"] == desired_hash:
            self._finish_intent(pair, desired)
            return {"status": "synced", "pair_id": pair_id, "recovery": ()}
        if external and choice not in {"library", "preset"}:
            raise ValueError("External changes require explicit library or preset choice")
        if not external and choice is not None:
            raise ValueError("Conflict choice is only valid for external changes")
        recovery = []
        if external:
            winner_data = expected[choice]
            if winner_data is None:
                raise ValueError("Chosen conflict copy is missing")
            self.validate_xml(winner_data)
            # Keep rejected pending edits even if neither current file contains them.
            if desired != winner_data:
                recovery.append(str(self._backup(library, desired)))
            for side, path in (("library", library), ("preset", preset)):
                if expected[side] is not None and expected[side] != winner_data:
                    recovery.append(str(self._backup(path, expected[side])))
            desired = winner_data
            # Persist the user's winner before replacing any theme file.
            intent = self._make_intent(pair, desired, expected)
            self._set_intent(pair, intent)
        replacements = {}
        for side, path in (("library", library), ("preset", preset)):
            old = expected[side]
            if old == desired:
                continue
            replacements[path] = old
        self._check_roots(require_both=True)
        for side, path in (("library", library), ("preset", preset)):
            self._path(path.parent, path.name)
            actual = path.read_bytes() if path.is_file() else None
            if actual != expected[side]:
                raise FileExistsError(f"Theme changed since resume preview: {path.name}")
        if replacements:
            write_theme_files(desired, tuple(replacements), expected=replacements)
        try:
            self._finish_intent(pair, desired)
        except Exception as exc:
            raise OSError("Theme files saved; pending intent remains for explicit recovery") from exc
        return {"status": "synced", "pair_id": pair_id, "recovery": tuple(recovery)}
