"""Atomic, filepath-keyed custom tags for manager theme records."""

import json
import os
from pathlib import Path
import tempfile

from .manager_favorites import normalize_path


MAX_TAG_LENGTH = 32
MAX_TAGS = 32


def normalize_tag(value):
    if not isinstance(value, str):
        raise ValueError("Tags must be text")
    tag = " ".join(value.split())
    if not tag:
        raise ValueError("Enter a tag")
    if len(tag) > MAX_TAG_LENGTH:
        raise ValueError(f"Tags must be {MAX_TAG_LENGTH} characters or fewer")
    return tag


def _normalized_tags(values):
    tags, seen = [], set()
    for value in values:
        tag = normalize_tag(value)
        key = tag.casefold()
        if key not in seen:
            tags.append(tag)
            seen.add(key)
    if len(tags) > MAX_TAGS:
        raise ValueError(f"The limit is {MAX_TAGS} tags per theme")
    return tags


class TagsStore:
    def __init__(self, path):
        self.path = Path(path)
        self.themes = {}
        self.error = None
        self.error_kind = None
        self._load_error = None
        self._source_bytes = None
        try:
            self._source_bytes = self.path.read_bytes()
        except FileNotFoundError:
            return
        except OSError as exc:
            self._set_load_error(exc)
            return
        try:
            data = json.loads(self._source_bytes.decode("utf8"))
            if (not isinstance(data, dict) or data.get("version") != 1
                    or not isinstance(data.get("themes"), dict)):
                raise ValueError("Invalid tags data")
            for filepath, values in data["themes"].items():
                if not isinstance(filepath, str) or not isinstance(values, list):
                    raise ValueError("Invalid tags data")
                self.themes[normalize_path(filepath)] = _normalized_tags(values)
        except (UnicodeError, json.JSONDecodeError, TypeError, ValueError) as exc:
            self._set_load_error(exc)

    def _set_load_error(self, exc):
        self.error = self._load_error = str(exc) or "Invalid tags data"
        self.error_kind = "load"

    def get(self, filepath):
        return tuple(self.themes.get(normalize_path(filepath), ()))

    def get_many(self, filepaths):
        result, seen = [], set()
        for filepath in filepaths:
            for tag in self.get(filepath):
                key = tag.casefold()
                if key not in seen:
                    result.append(tag)
                    seen.add(key)
        return tuple(result)

    def snapshot(self, records):
        counts = {}
        for record in records:
            for tag in self.get_many(
                    record.get("aliases", (record["filepath"],))):
                key = tag.casefold()
                if key in counts:
                    counts[key] = (counts[key][0], counts[key][1] + 1)
                else:
                    counts[key] = (tag, 1)
        return counts

    def remove_many(self, filepaths, value):
        key = str(value).casefold()
        updated = dict(self.themes)
        changed = False
        for filepath in dict.fromkeys(
                normalize_path(path) for path in filepaths):
            current = updated.get(filepath, [])
            remaining = [
                tag for tag in current if tag.casefold() != key]
            if len(remaining) == len(current):
                continue
            changed = True
            if remaining:
                updated[filepath] = remaining
            else:
                updated.pop(filepath, None)
        if changed:
            self._write(updated)
        return changed

    def add(self, filepath, value):
        tag = normalize_tag(value)
        path = normalize_path(filepath)
        current = self.themes.get(path, [])
        if any(item.casefold() == tag.casefold() for item in current):
            return False
        if len(current) >= MAX_TAGS:
            raise ValueError(f"The limit is {MAX_TAGS} tags per theme")
        updated = dict(self.themes)
        updated[path] = [*current, tag]
        self._write(updated)
        return True

    def remove(self, filepath, value):
        path = normalize_path(filepath)
        current = self.themes.get(path, [])
        updated_tags = [
            tag for tag in current if tag.casefold() != str(value).casefold()]
        if len(updated_tags) == len(current):
            return False
        updated = dict(self.themes)
        if updated_tags:
            updated[path] = updated_tags
        else:
            updated.pop(path, None)
        self._write(updated)
        return True

    def _write(self, themes):
        if self._load_error:
            raise ValueError(self._load_error)
        temporary = None
        try:
            current_bytes = (
                self.path.read_bytes() if self.path.exists() else None)
            if current_bytes != self._source_bytes:
                raise OSError("Tags changed on disk; reload manager")
            payload = json.dumps(
                {"version": 1, "themes": themes},
                ensure_ascii=False, sort_keys=True, indent=2).encode("utf8") + b"\n"
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                    "wb", dir=self.path.parent,
                    prefix=self.path.name + ".", suffix=".tmp",
                    delete=False) as stream:
                temporary = Path(stream.name)
                stream.write(payload)
            os.replace(temporary, self.path)
        except (OSError, UnicodeError) as exc:
            self.error = str(exc)
            self.error_kind = "save"
            if temporary is not None:
                try:
                    temporary.unlink()
                except OSError:
                    pass
            raise
        self.themes = themes
        self._source_bytes = payload
        self.error = self.error_kind = None


class UnavailableTagsStore:
    def __init__(self, error):
        self.error = str(error)
        self.error_kind = "load"

    def get(self, _filepath):
        return ()

    def get_many(self, _filepaths):
        return ()

    def snapshot(self, _records):
        return {}

    def remove_many(self, _filepaths, _value):
        raise OSError(self.error)

    def add(self, _filepath, _value):
        raise OSError(self.error)

    def remove(self, _filepath, _value):
        raise OSError(self.error)
