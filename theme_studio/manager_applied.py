"""Ephemeral receipts for themes applied by this Manager instance."""

import hashlib
import math
import os
from pathlib import Path
import struct
import uuid
from collections.abc import Set

_MAX_NODES = 100_000
_MAX_DEPTH = 64
_MAX_VALUE_BYTES = 1_048_576
_MAX_SEQUENCE_ITEMS = 10_000
_RNA_TYPES = {
    "BOOLEAN", "INT", "FLOAT", "STRING", "ENUM", "POINTER", "COLLECTION",
}


def fingerprint(theme, version, build_hash):
    """Return strict digest of all readable Theme RNA values, or None."""
    try:
        if build_identity(version, build_hash) is None:
            return None
        nodes = [0]
        ancestors = set()

        def visit(struct, depth):
            if depth > _MAX_DEPTH:
                raise ValueError("RNA nesting limit")
            rna = struct.bl_rna
            schema = rna.identifier
            if not isinstance(schema, str) or not schema:
                raise ValueError("Unknown RNA structure")
            pointer = struct.as_pointer()
            if not pointer:
                raise ValueError("Invalid RNA pointer")
            key = (schema, pointer)
            if key in ancestors:
                raise ValueError("RNA cycle")
            ancestors.add(key)
            try:
                properties = rna.properties
                names = set()
                result = []
                for prop in properties:
                    name = prop.identifier
                    if name == "rna_type":
                        continue
                    if name in names:
                        raise ValueError("Duplicate RNA property")
                    names.add(name)
                    if not isinstance(name, str) or not name:
                        raise ValueError("Invalid RNA identifier")
                    nodes[0] += 1
                    if nodes[0] > _MAX_NODES:
                        raise ValueError("RNA node limit")
                    kind = prop.type
                    if kind not in _RNA_TYPES:
                        raise ValueError("Unknown RNA property type")
                    if kind in {"POINTER", "COLLECTION"}:
                        fixed_type = prop.fixed_type
                        fixed_identifier = fixed_type.identifier
                        if (not isinstance(fixed_identifier, str)
                                or not fixed_identifier):
                            raise ValueError("Unknown RNA property structure")
                    is_array = False
                    if kind in {"BOOLEAN", "INT", "FLOAT"}:
                        is_array = prop.is_array
                        if type(is_array) is not bool:
                            raise ValueError("Unreadable RNA array metadata")
                    value = getattr(struct, name)
                    if kind in {"BOOLEAN", "INT", "FLOAT"}:
                        if is_array:
                            array_length = prop.array_length
                            if type(array_length) is not int or array_length < 0:
                                raise ValueError("Invalid RNA array metadata")
                            value = tuple(value)
                            if len(value) != array_length:
                                raise ValueError("Invalid RNA array")
                        else:
                            value = (value,)
                        if kind == "FLOAT":
                            if not all(math.isfinite(item) for item in value):
                                raise ValueError("Non-finite RNA value")
                        elif kind == "BOOLEAN":
                            if not all(type(item) is bool for item in value):
                                raise ValueError("Invalid boolean RNA value")
                        elif not all(type(item) is int for item in value):
                            raise ValueError("Invalid integer RNA value")
                        value = tuple(value)
                    elif kind == "STRING":
                        if not isinstance(value, str):
                            raise ValueError("Invalid string RNA value")
                        nodes[0] += 1
                        if nodes[0] > _MAX_NODES:
                            raise ValueError("RNA node limit")
                        encoded = value.encode("utf-8")
                        if len(encoded) > _MAX_VALUE_BYTES:
                            raise ValueError("RNA string too large")
                    elif kind == "ENUM":
                        is_enum_flag = prop.is_enum_flag
                        if type(is_enum_flag) is not bool:
                            raise ValueError("Unreadable enum flag metadata")
                        if is_enum_flag:
                            if not isinstance(value, Set):
                                raise ValueError("Invalid enum flag RNA value")
                            if not all(isinstance(item, str) for item in value):
                                raise ValueError("Invalid enum flag identifier")
                            nodes[0] += len(value)
                            if nodes[0] > _MAX_NODES:
                                raise ValueError("RNA node limit")
                            if len(value) > _MAX_SEQUENCE_ITEMS:
                                raise ValueError("RNA enum flag limit")
                            if any(
                                    len(item.encode("utf-8")) > _MAX_VALUE_BYTES
                                    for item in value):
                                raise ValueError("RNA enum identifier too large")
                            value = tuple(sorted(value))
                        elif not isinstance(value, str):
                            raise ValueError("Invalid enum RNA value")
                        elif len(value.encode("utf-8")) > _MAX_VALUE_BYTES:
                            raise ValueError("RNA enum identifier too large")
                    elif kind == "POINTER":
                        if value is not None and (
                                value.bl_rna.identifier != fixed_identifier):
                            raise ValueError("Unexpected RNA pointer structure")
                        value = (
                            None if value is None
                            else visit(value, depth + 1))
                    else:
                        items = tuple(value)
                        if len(items) > _MAX_SEQUENCE_ITEMS:
                            raise ValueError("RNA collection limit")
                        nodes[0] += len(items)
                        if nodes[0] > _MAX_NODES:
                            raise ValueError("RNA node limit")
                        if any(item.bl_rna.identifier != fixed_identifier
                               for item in items):
                            raise ValueError("Unexpected RNA collection structure")
                        value = tuple(visit(item, depth + 1) for item in items)
                    result.append((name, kind, value))
                return tuple(result)
            finally:
                ancestors.remove(key)

        if not isinstance(version, (tuple, list)) or len(version) != 3:
            return None
        version = tuple(version)
        if (any(type(part) is not int for part in version)
                or not isinstance(build_hash, str)):
            return None
        try:
            if len(build_hash.encode("utf-8")) > _MAX_VALUE_BYTES:
                return None
        except UnicodeError:
            return None
        state = visit(theme, 0)
        digest = hashlib.sha256()

        def feed(value):
            if value is None:
                digest.update(b"n")
            elif type(value) is bool:
                digest.update(b"b1" if value else b"b0")
            elif type(value) is int:
                encoded = str(value).encode("ascii")
                if len(encoded) > 0xFFFFFFFF:
                    raise ValueError("RNA integer too large")
                digest.update(b"i" + struct.pack(">I", len(encoded)) + encoded)
            elif type(value) is float:
                if not math.isfinite(value):
                    raise ValueError("Non-finite RNA value")
                digest.update(b"f" + struct.pack(">d", value))
            elif isinstance(value, str):
                encoded = value.encode("utf-8")
                if len(encoded) > _MAX_VALUE_BYTES:
                    raise ValueError("RNA string too large")
                digest.update(b"s" + struct.pack(">I", len(encoded)) + encoded)
            elif isinstance(value, (tuple, list)):
                if len(value) > _MAX_SEQUENCE_ITEMS:
                    raise ValueError("RNA sequence too large")
                digest.update(b"t" + struct.pack(">I", len(value)))
                for item in value:
                    feed(item)
            else:
                raise ValueError("Unsupported RNA fingerprint value")

        feed((tuple(version), str(build_hash), state))
        return digest.hexdigest()
    except Exception:
        return None


def build_identity(version, build_hash):
    if (not isinstance(version, (tuple, list)) or len(version) != 3
            or any(type(part) is not int for part in version)
            or not isinstance(build_hash, str)):
        return None
    try:
        if len(build_hash.encode("utf-8")) > _MAX_VALUE_BYTES:
            return None
    except UnicodeError:
        return None
    return tuple(version), build_hash


def canonical_source_identity(filepath, digest):
    try:
        if not isinstance(filepath, (str, os.PathLike)):
            return None
        if not isinstance(digest, str) or len(digest) != 64:
            return None
        if any(char not in "0123456789abcdef" for char in digest.lower()):
            return None
        path = os.path.normcase(str(Path(filepath).resolve(strict=True)))
    except (OSError, RuntimeError, TypeError, ValueError, OverflowError, UnicodeError):
        return None
    return path, digest.lower()


def source_identity(filepath, digest):
    return canonical_source_identity(filepath, digest)


def digest_file(filepath):
    try:
        return hashlib.sha256(Path(filepath).read_bytes()).hexdigest()
    except (OSError, RuntimeError, TypeError, ValueError, UnicodeError):
        return None


class AppliedReceipt:
    def __init__(self):
        self.pending = None
        self.receipts = {}
        self.invalidated = set()
        self.pending_identity = None
        self.last_identity = None
        self.canonical_paths = {}

    def request(self, filepath, digest, runtime_token):
        identity = canonical_source_identity(filepath, digest)
        if identity is None or runtime_token is None:
            return None
        self.cache_identity(filepath, identity)
        self.invalidated.discard(identity)
        self.cancel_all()
        nonce = uuid.uuid4().hex
        self.pending = (nonce, identity, runtime_token)
        self.pending_identity = identity
        return nonce

    def acknowledge(self, nonce, filepath, digest, runtime_token, snapshot):
        pending = self.pending
        identity = canonical_source_identity(filepath, digest)
        if (pending is None or identity is None
                or pending[0] != nonce or pending[1] != identity
                or pending[2] is not runtime_token
                or snapshot is None):
            return False
        if identity in self.invalidated:
            self.cancel_all()
            return False
        current_digest = digest_file(filepath)
        if current_digest != identity[1]:
            self.pending = None
            self.pending_identity = None
            return False
        previous = self.last_identity
        if previous is not None and previous != identity:
            self.receipts.pop(previous, None)
            self.invalidated.add(previous)
        for old in tuple(self.receipts):
            if old[0] == identity[0] and old != identity:
                self.receipts.pop(old, None)
                self.invalidated.add(old)
        self.pending = None
        self.pending_identity = None
        self.receipts[identity] = snapshot
        self.last_identity = identity
        return True

    def cancel(self, nonce):
        if self.pending is not None and self.pending[0] == nonce:
            self.pending = None
            self.pending_identity = None

    def cancel_all(self):
        self.pending = None
        self.pending_identity = None

    def applied(self, filepath, digest, snapshot):
        identity = self._lookup_identity(filepath, digest)
        if identity is None or snapshot is None:
            return False
        if identity in self.invalidated:
            return False
        acknowledged = self.receipts.get(identity)
        if acknowledged is None:
            return False
        if acknowledged != snapshot:
            self.receipts.pop(identity, None)
            self.invalidated.add(identity)
            if self.last_identity == identity:
                self.last_identity = None
            return False
        self.last_identity = identity
        return True

    def has_candidate(self, filepath, digest):
        identity = self._lookup_identity(filepath, digest)
        return identity is not None and identity in self.receipts

    def _lookup_identity(self, filepath, digest):
        normalized = self._normalized_identity(filepath, digest)
        if normalized is None:
            return None
        path = self.canonical_paths.get(normalized[0], normalized[0])
        return path, normalized[1]

    @staticmethod
    def _normalized_identity(filepath, digest):
        if not isinstance(filepath, (str, os.PathLike)):
            return None
        if (not isinstance(digest, str) or len(digest) != 64
                or any(char not in "0123456789abcdef"
                       for char in digest.lower())):
            return None
        try:
            path = os.path.normcase(os.path.normpath(os.fspath(filepath)))
        except (TypeError, ValueError, UnicodeError):
            return None
        return path, digest.lower()

    def cache_identity(self, filepath, identity):
        if identity is not None:
            key = os.path.normcase(os.path.normpath(os.fspath(filepath)))
            self.canonical_paths[key] = identity[0]

    def invalidate_changed(self, filepath, digest):
        identity = canonical_source_identity(filepath, digest)
        if identity is not None:
            self.canonical_paths[os.path.normcase(os.path.normpath(
                os.fspath(filepath)))] = identity[0]
            if (self.pending_identity is not None
                    and self.pending_identity[0] == identity[0]
                    and self.pending_identity != identity):
                self.cancel_all()
            if self.last_identity is not None and self.last_identity != identity:
                self.last_identity = None
            for old in tuple(self.receipts):
                if old[0] == identity[0] and old != identity:
                    self.receipts.pop(old, None)
                    self.invalidated.add(old)

    def invalidate_snapshot(self, filepath, digest):
        identity = canonical_source_identity(filepath, digest)
        if identity is not None:
            if self.pending_identity == identity:
                self.cancel_all()
            if self.last_identity == identity:
                self.last_identity = None
            self.receipts.pop(identity, None)
            self.invalidated.add(identity)

    def invalidate_missing(self, identities):
        identities = set(identities)
        current_paths = {path for path, _digest in identities}
        self.canonical_paths = {
            key: value for key, value in self.canonical_paths.items()
            if value in current_paths}
        if (self.pending_identity is not None
                and self.pending_identity[0] in current_paths
                and self.pending_identity not in identities):
            self.cancel_all()
        if (self.last_identity is not None
                and self.last_identity[0] in current_paths
                and self.last_identity not in identities):
            self.last_identity = None
        for old in tuple(self.receipts):
            if old[0] in current_paths and old not in identities:
                self.receipts.pop(old, None)
                self.invalidated.add(old)
        for old in tuple(self.invalidated):
            if old[0] not in current_paths and old not in self.receipts:
                self.invalidated.discard(old)
