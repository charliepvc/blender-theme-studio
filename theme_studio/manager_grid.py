"""Small visual grid that composes the isolated reference card."""

from dataclasses import dataclass, replace
import math

from .manager_viewport import OffscreenViewport
from .manager_tags import MAX_TAGS, normalize_tag


GRID_PADDING = 18.0
GRID_GAP = 16.0
GRID_SCROLL_STEP = 120.0


def _record_paths(record):
    paths = record.get("aliases", (record["filepath"],))
    return tuple(dict.fromkeys(paths)) or (record["filepath"],)


@dataclass(frozen=True)
class GridGeometry:
    bounds: tuple[float, float, float, float]
    card_size: tuple[float, float]
    padding: float
    gap: float
    viewport: tuple[float, float, float, float]
    columns: int
    rows: int
    cells: tuple[tuple[float, float, float, float], ...]
    visible_indices: tuple[int, ...]
    scroll_offset: float
    max_scroll: float


def layout_grid(
        bounds, ui_scale, item_count, card_size, scroll_offset=0.0,
        top_padding=None):
    x, y, width, height = bounds
    width, height = max(0.0, width), max(0.0, height)
    scale = max(0.0, ui_scale)
    card_width, card_height = (
        card_size[0] * scale * 0.85,
        card_size[1] * scale * 0.85)
    padding, gap = GRID_PADDING * scale, GRID_GAP * scale
    top_padding = (
        GRID_PADDING if top_padding is None else top_padding) * scale
    viewport = (x + padding, y + padding,
                max(0.0, width - 2 * padding),
                max(0.0, height - padding - top_padding))
    empty = GridGeometry(
        (x, y, width, height), (card_width, card_height), padding, gap,
        viewport, 0, 0, (), (), 0.0, 0.0)
    if scale == 0 or width <= 0 or height <= 0 or item_count <= 0:
        return empty

    max_columns = math.floor((viewport[2] + gap) / (card_width + gap))
    max_rows = math.floor((viewport[3] + gap) / (card_height + gap))
    if max_columns <= 0 or max_rows <= 0:
        return empty

    columns = min(item_count, max_columns)
    rows = math.ceil(item_count / columns)
    grid_height = rows * card_height + (rows - 1) * gap
    max_scroll = max(0.0, grid_height - viewport[3])
    scroll_offset = min(max(0.0, scroll_offset), max_scroll)
    top = viewport[1] + viewport[3]
    candidates = (
        (index, (viewport[0] + index % columns * (card_width + gap),
                 top - card_height - index // columns *
                 (card_height + gap) + scroll_offset,
                 card_width, card_height))
        for index in range(item_count))
    vx, vy, vw, vh = viewport
    visible = tuple(
        (index, cell) for index, cell in candidates
        if cell[1] + cell[3] > vy and cell[1] < vy + vh)
    return GridGeometry(
        (x, y, width, height), (card_width, card_height), padding, gap,
        viewport, columns, rows, tuple(cell for _, cell in visible),
        tuple(index for index, _ in visible), scroll_offset, max_scroll)


class ThemeCardGrid:
    """Draw repeated fixture cards using one shared card/resource owner."""

    def __init__(self, card, ui_scale, card_size, item_count=8, records=None,
                 favorites=None, tags=None):
        self.card = card
        self.ui_scale = ui_scale
        self.card_size = card_size
        self.top_padding = GRID_PADDING
        self.all_records = None if records is None else tuple(records)
        self.favorites = favorites
        self.tags = tags
        self.favorites_only = False
        self.tag_filter = None
        self.favorite_error = getattr(favorites, "error", None)
        self.favorite_error_kind = "load" if self.favorite_error else None
        self.tag_error = getattr(tags, "error", None)
        self.tag_error_kind = getattr(tags, "error_kind", None)
        self.records = (
            None if records is None else
            tuple(sorted(
                self.all_records,
                key=lambda item: (
                    item.get("name", "").casefold(),
                    item.get("filepath", "").casefold()))))
        self.query = ""
        self.sort_descending = False
        self.item_count = item_count if records is None else len(self.records)
        self._viewport = OffscreenViewport(card)
        self.closed = False
        self.selected_index = None
        self.scroll_offset = 0.0
        self.last_action = None
        self.last_favorite_saved = False

    @property
    def total_count(self):
        return 0 if self.all_records is None else len(self.all_records)

    @property
    def tag_counts(self):
        return {} if self.tags is None or self.all_records is None else (
            self.tags.snapshot(self.all_records))

    @property
    def empty_message(self):
        if self.query:
            return "No matching themes"
        if self.tag_filter:
            return f"No themes tagged “{self.tag_filter}”"
        return ("No favorite themes" if self.favorites_only
                else "No local themes found")

    def set_view(self, query, descending=False):
        if self.all_records is None:
            return False
        selected_path = (
            self.selected_record.get("filepath")
            if self.selected_record is not None else None)
        query = str(query)
        descending = bool(descending)
        changed = query != self.query or descending != self.sort_descending
        self.query = query
        self.sort_descending = descending
        visible = (
            item for item in self.all_records
            if (query.casefold() in item.get("name", "").casefold()
                and (not self.favorites_only or self._is_favorite(item))
                and (self.tag_filter is None
                     or self._has_tag(item, self.tag_filter))))
        self.records = tuple(sorted(
            visible,
            key=lambda item: (
                item.get("name", "").casefold(),
                item.get("filepath", "").casefold()),
            reverse=descending))
        self.item_count = len(self.records)
        self.scroll_offset = 0.0
        self.selected_index = (
            next((index for index, item in enumerate(self.records)
                  if item.get("filepath") == selected_path), None)
            if selected_path is not None else None)
        return changed

    def _is_favorite(self, record):
        return (self.favorites is not None
                and any(self.favorites.contains(path)
                        for path in _record_paths(record)))

    def _tags_for_record(self, record):
        if self.tags is None:
            return ()
        paths = _record_paths(record)
        if len(paths) > 1 and hasattr(self.tags, "get_many"):
            return self.tags.get_many(paths)
        tags, seen = [], set()
        for path in paths:
            for tag in self.tags.get(path):
                if tag.casefold() not in seen:
                    tags.append(tag)
                    seen.add(tag.casefold())
        return tuple(tags)

    def _has_tag(self, record, tag):
        return (self.tags is not None and any(
            item.casefold() == tag.casefold()
            for item in self._tags_for_record(record)))

    def set_tag_filter(self, tag):
        tag = None if tag is None else str(tag)
        if tag and self.tag_filter and tag.casefold() == self.tag_filter.casefold():
            tag = None
        if tag == self.tag_filter:
            return False
        self.tag_filter = tag
        self.set_view(self.query, self.sort_descending)
        return True

    def _refresh_tags(self):
        if self.tag_filter and not any(
                key == self.tag_filter.casefold()
                for key in self.tag_counts):
            self.tag_filter = None
        self.set_view(self.query, self.sort_descending)

    def add_tag(self, filepath, tag):
        if self.tags is None:
            return False
        record = filepath if isinstance(filepath, dict) else None
        paths = (_record_paths(record) if record else (filepath,))
        try:
            if len(paths) > 1:
                if not hasattr(self.tags, "add"):
                    raise OSError("Paired tag storage is unavailable")
                tag = normalize_tag(tag)
                current = self._tags_for_record(record)
                tag_key = tag.casefold()
                if any(item.casefold() == tag_key for item in current):
                    self.tag_error = "Tag already exists"
                    self.tag_error_kind = "validation"
                    return False
                if len(current) >= MAX_TAGS:
                    raise ValueError(
                        f"The limit is {MAX_TAGS} tags per theme")
                changed = self.tags.add(record["filepath"], tag)
            else:
                changed = self.tags.add(paths[0], tag)
        except (OSError, UnicodeError, ValueError) as exc:
            self.tag_error = str(exc)
            self.tag_error_kind = getattr(
                self.tags, "error_kind", None) or (
                    "validation" if isinstance(exc, ValueError) else "save")
            return False
        if not changed:
            self.tag_error = "Tag already exists"
            self.tag_error_kind = "validation"
            return False
        if changed:
            self._refresh_tags()
        self.tag_error = None
        self.tag_error_kind = None
        return changed

    def remove_tag(self, filepath, tag):
        if self.tags is None:
            return False
        record = filepath if isinstance(filepath, dict) else None
        paths = (_record_paths(record) if record else (filepath,))
        try:
            if len(paths) > 1:
                if not hasattr(self.tags, "remove_many"):
                    raise OSError("Paired tag storage is unavailable")
                changed = self.tags.remove_many(paths, tag)
            else:
                changed = self.tags.remove(paths[0], tag)
        except (OSError, UnicodeError, ValueError) as exc:
            self.tag_error = str(exc)
            self.tag_error_kind = getattr(
                self.tags, "error_kind", None) or "save"
            return False
        if changed:
            self._refresh_tags()
        self.tag_error = None
        self.tag_error_kind = None
        return changed

    def set_favorites_only(self, enabled):
        if self.all_records is None or bool(enabled) == self.favorites_only:
            return False
        self.favorites_only = bool(enabled)
        self.set_view(self.query, self.sort_descending)
        return True

    def replace_records(self, records, preferred_filepath=None):
        if self.all_records is None:
            return False
        selected = self.selected_record
        preferred = preferred_filepath or (
            selected.get("filepath") if selected else None)
        self.all_records = tuple(records)
        self.records = self.all_records
        self.item_count = len(self.records)
        self.selected_index = None
        if preferred:
            self.selected_index = next(
                (index for index, record in enumerate(self.records)
                 if preferred in _record_paths(record)), None)
        if self.tag_filter and self.tag_filter.casefold() not in self.tag_counts:
            self.tag_filter = None
        self.set_view(self.query, self.sort_descending)
        return True

    def toggle_favorite(self, record):
        if self.favorites is None:
            return False
        try:
            paths = _record_paths(record)
            if len(paths) > 1:
                if not hasattr(self.favorites, "set_many"):
                    raise OSError("Paired favorite storage is unavailable")
                if self._is_favorite(record):
                    self.favorites.set_many(paths, False)
                else:
                    self.favorites.set_many((record["filepath"],), True)
            else:
                self.favorites.toggle(record["filepath"])
        except (OSError, UnicodeError, ValueError) as exc:
            self.favorite_error = str(exc)
            self.favorite_error_kind = (
                "load" if getattr(self.favorites, "_load_error", None)
                else "save")
            return False
        self.favorite_error = None
        self.favorite_error_kind = None
        self.set_view(self.query, self.sort_descending)
        return True

    def prepare_resize(self, content_rect):
        if self.closed:
            return
        geometry = layout_grid(
            content_rect, self.ui_scale, self.item_count, self.card_size,
            self.scroll_offset, self.top_padding)
        self.scroll_offset = geometry.scroll_offset
        if (not geometry.max_scroll or geometry.viewport[2] <= 0
                or geometry.viewport[3] <= 0):
            return
        # GPUOffScreen creation restores Blender's back framebuffer.
        self._viewport.prepare(geometry.viewport)

    def handle_event(self, event, content_rect):
        self.last_action = None
        self.last_favorite_saved = False
        if self.closed:
            return False, False
        geometry = layout_grid(
            content_rect, self.ui_scale, self.item_count, self.card_size,
            self.scroll_offset, self.top_padding)
        self.scroll_offset = geometry.scroll_offset
        x, y = event.mouse_region_x, event.mouse_region_y
        vx, vy, vw, vh = geometry.viewport
        if event.type in {"WHEELUPMOUSE", "WHEELDOWNMOUSE"}:
            if not (vx <= x < vx + vw and vy <= y < vy + vh):
                return False, False
            step = GRID_SCROLL_STEP * self.ui_scale
            offset = (geometry.scroll_offset - step
                      if event.type == "WHEELUPMOUSE"
                      else geometry.scroll_offset + step)
            self.scroll_offset = min(max(0.0, offset), geometry.max_scroll)
            return True, self.scroll_offset != geometry.scroll_offset
        if event.type != "LEFTMOUSE" or event.value != "PRESS":
            if event.type == "RIGHTMOUSE" and event.value == "PRESS":
                if not (vx <= x < vx + vw and vy <= y < vy + vh):
                    return False, False
                for index, (cell_x, cell_y, cell_width, cell_height) in zip(
                        geometry.visible_indices, geometry.cells):
                    if (cell_x <= x < cell_x + cell_width
                            and cell_y <= y < cell_y + cell_height):
                        self.selected_index = index
                        self.last_action = "context_menu"
                        return True, True
                return True, False
            return False, False
        if not (vx <= x < vx + vw and vy <= y < vy + vh):
            return False, False
        for index, (cell_x, cell_y, cell_width, cell_height) in zip(
                geometry.visible_indices, geometry.cells):
            if (cell_x <= x < cell_x + cell_width
                    and cell_y <= y < cell_y + cell_height):
                if self.records is not None and self.favorites is not None:
                    record = self.records[index]
                    state = self.card.state_for(
                        record, selected=index == self.selected_index)
                    star = self.card.favorite_bounds(
                        (cell_x, cell_y, cell_width, cell_height), state)
                    if (star[0] <= x < star[0] + star[2]
                            and star[1] <= y < star[1] + star[3]):
                        previous_error = self.favorite_error
                        self.last_favorite_saved = self.toggle_favorite(record)
                        self.last_action = "favorite"
                        return True, self.last_favorite_saved or (
                            self.favorite_error != previous_error)
                if self.selected_index == index:
                    return True, False
                self.selected_index = index
                self.last_action = "select"
                return True, True
        if self.selected_index is not None:
            self.selected_index = None
            self.last_action = "deselect"
            return True, True
        return True, False

    def draw(self, content_rect):
        if self.closed:
            return
        geometry = layout_grid(
            content_rect, self.ui_scale, self.item_count, self.card_size,
            self.scroll_offset, self.top_padding)
        self.scroll_offset = geometry.scroll_offset
        if self.records is not None and not self.records:
            x, y, width, height = geometry.viewport
            self.card.draw_details_text(
                self.empty_message, (x + width / 2, y + height / 2),
                14 * self.ui_scale, self.card.style.muted_text,
                center_x=x + width / 2, center_y=y + height / 2)
            return

        def draw_cells():
            for index, cell in zip(geometry.visible_indices, geometry.cells):
                if self.records is None:
                    state = replace(
                        self.card.state, selected=index == self.selected_index)
                else:
                    state = self.card.state_for(
                        self.records[index], selected=index == self.selected_index)
                    if self.tags is not None:
                        state = replace(
                            state,
                            tags=self._tags_for_record(self.records[index]))
                    if self.favorites is not None:
                        state = replace(
                            state,
                            favorite=self._is_favorite(self.records[index]))
                self.card.draw(cell, state)

        if geometry.max_scroll and geometry.viewport[2] > 0 and geometry.viewport[3] > 0:
            self._draw_scrolled(geometry.viewport, draw_cells)
        else:
            draw_cells()

    @property
    def selected_record(self):
        if self.records is None or self.selected_index is None:
            return None
        return self.records[self.selected_index]

    def _draw_scrolled(self, viewport, draw):
        self._viewport.draw(viewport, draw)

    def _free_offscreen(self):
        self._viewport.close()

    @property
    def _offscreen(self):
        return self._viewport.offscreen

    @property
    def _offscreen_size(self):
        return self._viewport.size

    @property
    def _composite_shader(self):
        return self._viewport.shader

    def close(self):
        if self.closed:
            return
        self.closed = True
        card, self.card = self.card, None
        try:
            self._free_offscreen()
        finally:
            card.close()
