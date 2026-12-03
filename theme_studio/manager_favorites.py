"""Small atomic JSON store for manager favorite source paths."""

import json
import os
from pathlib import Path
import tempfile


def normalize_path(filepath):
    return os.path.normcase(os.path.abspath(os.path.normpath(os.fspath(filepath))))


class FavoritesStore:
    def __init__(self, path):
        self.path = Path(path)
        self.paths = set()
        self.error = None
        self._load_error = None
        if not self.path.exists():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf8"))
            if (not isinstance(data, dict) or data.get("version") != 1
                    or not isinstance(data.get("paths"), list)
                    or not all(isinstance(item, str) for item in data["paths"])):
                raise ValueError("Invalid favorites data")
            self.paths = {normalize_path(item) for item in data["paths"]}
        except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
            self.error = self._load_error = str(exc) or "Invalid favorites data"

    def contains(self, filepath):
        return normalize_path(filepath) in self.paths

    def toggle(self, filepath):
        if self._load_error:
            raise ValueError(self._load_error)
        path = normalize_path(filepath)
        updated = self.paths ^ {path}
        self._write_paths(updated)
        self.paths = updated
        return path in updated

    def set_many(self, filepaths, enabled):
        if self._load_error:
            raise ValueError(self._load_error)
        paths = {normalize_path(filepath) for filepath in filepaths}
        updated = self.paths | paths if enabled else self.paths - paths
        if updated == self.paths:
            return False
        self._write_paths(updated)
        self.paths = updated
        return True

    def _write_paths(self, updated):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(
                    "w", encoding="utf8", dir=self.path.parent,
                    prefix=self.path.name + ".", suffix=".tmp",
                    delete=False) as stream:
                temporary = Path(stream.name)
                json.dump({"version": 1, "paths": sorted(updated)}, stream,
                          ensure_ascii=False, indent=2)
                stream.write("\n")
            os.replace(temporary, self.path)
        except (OSError, UnicodeError) as exc:
            self.error = str(exc)
            if temporary is not None:
                try:
                    temporary.unlink()
                except OSError:
                    pass
            raise
        self.error = None


class UnavailableFavoritesStore:
    def __init__(self, error):
        self.paths = set()
        self.error = str(error)

    def contains(self, _filepath):
        return False

    def toggle(self, _filepath):
        raise OSError(self.error)

    def set_many(self, _filepaths, _enabled):
        raise OSError(self.error)
