"""Read-only theme inspector fixture and its disclosure control."""

from dataclasses import dataclass

from .manager_card import widget_radius_for
from .manager_viewport import OffscreenViewport


DETAILS_WIDTH = 280.0
COLLAPSED_WIDTH = 28.0
DETAILS_SCROLL_STEP = 72.0
DETAILS_HEADER_SHIFT = 24.0
DETAILS_CONTENT_INSET = 36.0
DETAILS_STATUS_PALETTE_GAP = 26.0
DETAILS_GROUP_GAP = 20.0
DETAILS_LABEL_CONTROL_GAP = 10.0
DETAILS_FIELD_HEIGHT = 36.0
DETAILS_BOTTOM_GAP = 20.0
CHEVRON_HIT_SIZE = 26.0
CHEVRON_BUTTON_SIZE = 22.0
CHEVRON_ICON_SIZE = 14.0
CHEVRON_RADIUS = 6.0
PALETTE = (
    (28 / 255, 30 / 255, 34 / 255),
    (68 / 255, 70 / 255, 74 / 255),
    (191 / 255, 199 / 255, 208 / 255),
    (53 / 255, 69 / 255, 83 / 255),
    (245 / 255, 153 / 255, 33 / 255),
)
PALETTE_ROLES = ("view", "panel", "selection", "text", "active")


def _square_rect(x, y, size):
    side = round(size)
    return round(x), round(y), side, side


def chevron_button_bounds(hit_bounds, scale):
    x, y, width, height = hit_bounds
    size = min(CHEVRON_BUTTON_SIZE * scale, width, height)
    return _square_rect(
        x + (width - size) / 2, y + (height - size) / 2, size)


def draw_chevron_button(card, hit_bounds, fill, color, icon, scale):
    button = chevron_button_bounds(hit_bounds, scale)
    radius = getattr(card, "widget_radius", None)
    card.draw_details_fill(
        button, fill,
        radius("regular", button[3]) if callable(radius)
        else CHEVRON_RADIUS * scale)
    size = min(CHEVRON_ICON_SIZE * scale, button[2], button[3])
    # Mirrored source PNG alpha bounds sit four pixels on opposite sides of center.
    optical_offset = (4 / 192) * size
    if icon == "chevron-right":
        optical_offset = -optical_offset
    card.draw_details_icon(
        icon, (
            button[0] + (button[2] - size) / 2 + optical_offset,
            button[1] + (button[3] - size) / 2, size, size), color)


@dataclass(frozen=True)
class DetailsGeometry:
    bounds: tuple[float, float, float, float]
    toggle: tuple[float, float, float, float]
    scale: float


@dataclass(frozen=True)
class DetailsContentGeometry:
    title: tuple[float, float]
    favorite: tuple[float, float, float, float]
    status: tuple[float, float, float, float]
    preview: tuple[float, float, float, float] | None
    palette: tuple[tuple[float, float, float, float], ...]
    name_label: tuple[float, float]
    name_box: tuple[float, float, float, float]
    tags_label: tuple[float, float]
    tags: tuple[tuple[float, float, float, float], ...]
    tag_remove: tuple[tuple[float, float, float, float], ...]
    tag_add: tuple[float, float, float, float]
    actions: tuple[tuple[float, float, float, float], ...]
    scale: float
    tag_editor: tuple[float, float, float, float] | None = None
    tag_rows: int = 1
    tag_extra: float = 0.0
    content_height: float = 0.0


@dataclass(frozen=True)
class DetailsScrollGeometry:
    viewport: tuple[float, float, float, float]
    content_bounds: tuple[float, float, float, float]
    scroll_offset: float
    max_scroll: float


def layout_details(bounds, ui_scale, expanded, header_center=None):
    x, y, width, height = bounds
    scale = min(max(0.0, ui_scale), height / 240.0,
                width / (DETAILS_WIDTH if expanded else COLLAPSED_WIDTH))
    panel_width = min(
        (DETAILS_WIDTH if expanded else COLLAPSED_WIDTH) * scale,
        max(0.0, width))
    panel = (x + width - panel_width, y, panel_width, max(0.0, height))
    toggle_size = min(CHEVRON_HIT_SIZE * scale, panel_width, max(0.0, height))
    toggle_height = toggle_size
    center_y = (
        y + height - 40.0 * scale
        if header_center is None else header_center)
    min_center = y + toggle_height / 2
    max_center = max(min_center, y + height - toggle_height / 2)
    center_y = min(max(center_y, min_center), max_center)
    toggle = _square_rect(
        panel[0] + min(4.0 * scale, max(
            0.0, (panel_width - toggle_size) / 2)),
        center_y - toggle_height / 2, toggle_size)
    return DetailsGeometry(panel, toggle, scale)


def layout_details_content(
        bounds, scale, applied, measure, header_center=None,
        tag_values=None, editing_tag=False, tag_draft="",
        preview_visible=False):
    x, y, width, height = bounds
    unit = scale
    left = x + DETAILS_CONTENT_INSET * scale
    inner_width = max(0.0, width - DETAILS_CONTENT_INSET * scale -
                      18 * scale)
    right = left + inner_width
    top = y + height
    header_shift = DETAILS_HEADER_SHIFT * scale
    if header_center is not None:
        header_shift += header_center - (top - 40 * scale)

    def position(offset):
        return left, top - offset * unit + header_shift

    def box(offset, box_height, left=left, box_width=inner_width):
        return (left, top - (offset + box_height) * unit + header_shift,
                box_width, box_height * unit)

    preview = None
    if preview_visible and inner_width > 0:
        preview_height = inner_width * 9 / 16
        preview_top_offset = 96 + DETAILS_GROUP_GAP
        preview = (
            left,
            top - preview_top_offset * unit - preview_height + header_shift,
            inner_width, preview_height)
        palette_top_offset = (
            preview_top_offset + preview_height / unit +
            DETAILS_GROUP_GAP if unit else 0.0)
    else:
        palette_top_offset = (
            96 + DETAILS_GROUP_GAP if tag_values is not None
            else 134 + DETAILS_STATUS_PALETTE_GAP)
    swatch_size = min(44 * scale, max(0.0, (inner_width - 16 * scale) / 5))
    palette_y = (
        top - (palette_top_offset * unit + swatch_size) + header_shift)
    palette = tuple(
        (left + index * (swatch_size + 4 * scale), palette_y,
         swatch_size, swatch_size)
        for index in range(5))

    def label_height(text):
        return (measure(text, 12 * unit, "tag")[1] / unit
                if unit else 0.0)

    swatch_size_units = swatch_size / unit if unit else 0.0
    name_label_offset = (
        palette_top_offset + swatch_size_units +
        DETAILS_GROUP_GAP + label_height("Name"))
    name_box_offset = name_label_offset + DETAILS_LABEL_CONTROL_GAP
    name_box_bottom = name_box_offset + DETAILS_FIELD_HEIGHT
    tags_label_offset = (
        name_box_bottom + DETAILS_GROUP_GAP + label_height("Tags"))
    tag_top_offset = (
        tags_label_offset + DETAILS_LABEL_CONTROL_GAP)
    tag_base_offset = tag_top_offset + 28
    tag_base_y = top - tag_base_offset * unit + header_shift
    tag_editor = None
    tag_rows = 1
    tag_extra = 0.0
    tag_extra_units = 0.0
    if tag_values is None:
        tag_widths = (min(82 * unit, inner_width),
                      min(66 * unit, max(0.0, inner_width - 90 * unit)))
        tags = (
            (left, tag_base_y, tag_widths[0], 28 * unit),
            (left + 90 * unit, tag_base_y, tag_widths[1], 28 * unit),
        )
        remove_size = min(14 * scale, tags[0][3])
        tag_remove = tuple(
            (rect[0] + rect[2] - remove_size - 5 * scale,
             rect[1] + (rect[3] - remove_size) / 2,
             remove_size, remove_size)
            for rect in tags)
        tag_add = _square_rect(left + 174 * scale, tag_base_y, 28 * scale)
    else:
        tags, removes = [], []
        cursor_x, row = left, 0
        pill_height, row_step = 28 * unit, 34 * unit
        remove_size = min(14 * scale, pill_height)

        def next_row():
            nonlocal cursor_x, row
            cursor_x, row = left, row + 1

        for tag in tag_values:
            text_width = measure(tag, 12 * unit, "tag")[0]
            pill_width = min(
                inner_width, text_width + remove_size + 22 * unit)
            if cursor_x > left and cursor_x + pill_width > right:
                next_row()
            rect = (cursor_x, tag_base_y - row * row_step,
                    pill_width, pill_height)
            tags.append(rect)
            removes.append((
                rect[0] + rect[2] - remove_size - 5 * unit,
                rect[1] + (rect[3] - remove_size) / 2,
                remove_size, remove_size))
            cursor_x += pill_width + 6 * unit

        if editing_tag:
            editor_width = min(
                inner_width, max(90 * unit,
                                 measure(tag_draft or " ", 12 * unit, "tag")[0]
                                 + 18 * unit))
            if cursor_x > left and cursor_x + editor_width > right:
                next_row()
            tag_editor = (
                cursor_x, tag_base_y - row * row_step,
                max(0.0, min(editor_width, right - cursor_x)), pill_height)
            tag_add = (0.0, 0.0, 0.0, 0.0)
        elif len(tag_values) < 32:
            if cursor_x > left and cursor_x + 30 * unit > right:
                next_row()
            tag_add = (
                cursor_x, tag_base_y - row * row_step,
                max(0.0, min(28 * unit, right - cursor_x)), pill_height)
            if tag_add[2] == tag_add[3]:
                tag_add = _square_rect(
                    tag_add[0], tag_add[1], tag_add[2])
        else:
            tag_add = (0.0, 0.0, 0.0, 0.0)
        tag_rows = row + 1
        tag_extra_units = (tag_rows - 1) * 34
        tag_extra = tag_extra_units * unit
        tag_remove = tuple(removes)
    content_height = (
        tag_base_offset + tag_extra_units + DETAILS_BOTTOM_GAP) * unit
    action_gap = 8 * scale
    action_size = 38 * scale
    apply_width = action_size if applied else min(
        46 * scale + measure("Apply", 12 * scale, "tag")[0],
        max(action_size, inner_width - 2 * action_size - 2 * action_gap))
    action_total = apply_width + 2 * action_size + 2 * action_gap
    action_start = round(left + max(0.0, (inner_width - action_total) / 2))
    action_y = round(y + 10 * scale)
    actions = (
        (action_start, action_y, apply_width, action_size),
        (action_start + apply_width + action_gap,
         action_y, action_size, action_size),
        (action_start + apply_width + action_gap + action_size + action_gap,
         action_y, action_size, action_size),
    )
    status_text = "Active Theme"
    text_width, text_height = measure(status_text, 12 * scale, "tag")
    status_width = min(
        33 * scale + text_width, inner_width)
    status_height = max(28 * scale, text_height + 10 * scale)
    return DetailsContentGeometry(
        position(96),
        (right - 18 * scale,
         top - 95 * unit + header_shift, 18 * scale, 18 * scale),
        (left, top - 134 * unit + header_shift,
         status_width, status_height),
        preview,
        palette,
        position(name_label_offset),
        box(name_box_offset, DETAILS_FIELD_HEIGHT),
        position(tags_label_offset),
        tags, tag_remove, tag_add,
        actions,
        unit, tag_editor, tag_rows, tag_extra, content_height)


def layout_details_scroll(
        bounds, scale, scroll_offset, measure, header_center=None,
        tag_values=None, editing_tag=False, tag_draft="",
        preview_visible=False):
    x, y, width, height = bounds
    top = y + height
    base = layout_details_content(
        bounds, scale, False, measure, header_center,
        tag_values, editing_tag, tag_draft, preview_visible)
    action_bottom = base.actions[0][1] + base.actions[0][3]
    header_shift = DETAILS_HEADER_SHIFT * scale
    if header_center is not None:
        header_shift += header_center - (top - 40 * scale)
    inset_top_offset = (
        96 + DETAILS_GROUP_GAP
        if preview_visible or tag_values is not None else 160)
    header_inset = inset_top_offset * scale - header_shift
    viewport = (
        x, action_bottom + 8 * scale, width,
        max(0.0, top - header_inset - (action_bottom + 8 * scale)))
    content_height = base.content_height
    overflow = max(0.0, content_height - header_inset)
    max_scroll = max(0.0, overflow - viewport[3])
    offset = min(max(0.0, scroll_offset), max_scroll)
    content_top = viewport[1] + viewport[3] + header_inset + offset
    content_bounds = (
        x, content_top - content_height, width, content_height)
    return DetailsScrollGeometry(viewport, content_bounds, offset, max_scroll)


def toggle_hit(geometry, x, y):
    tx, ty, width, height = geometry.toggle
    return tx <= x < tx + width and ty <= y < ty + height


class ThemeDetailsPanel:
    """Render fixture metadata using the card's shared drawing resources."""

    expanded_width = DETAILS_WIDTH
    collapsed_width = COLLAPSED_WIDTH

    def __init__(self, card, panel_fill, panel_text, applied=False,
                 record=None, data_mode=False, favorites=None, tags=None):
        self.card = card
        self._panel_fill = tuple(panel_fill[:3])
        self._panel_text = tuple(panel_text[:3])
        colors = getattr(card, "theme_colors", {})
        self.colors = colors
        self.applied = bool(applied)
        self.record = record
        self.data_mode = data_mode
        self.favorites = favorites
        self.tags = tags
        self.tag_editing = False
        self.tag_draft = ""
        self.tag_cursor = 0
        self.tag_error = getattr(tags, "error", None)
        self.tag_error_kind = getattr(tags, "error_kind", None)
        self.scroll_offset = 0.0
        self.scroll_viewport = OffscreenViewport(card)
        self.closed = False

    @property
    def panel_fill(self):
        return tuple(self.colors.get("surface", self._panel_fill)[:3])

    @property
    def panel_text(self):
        return self.colors.get("regular_text", self._panel_text)

    @property
    def field_fill(self):
        return self.colors.get("field_inner", self.panel_fill)

    @property
    def field_text(self):
        return self.colors.get("field_text", self.panel_text)

    @property
    def field_selected(self):
        return self.colors.get("field_selected", self.field_fill)

    @property
    def button_fill(self):
        return self.colors.get("regular_inner", self.panel_fill)

    @property
    def button_text(self):
        return self.colors.get("regular_text", self.panel_text)

    @property
    def button_selected(self):
        return self.colors.get("regular_selected", self.button_fill)

    def prepare_resize(
            self, bounds, ui_scale, expanded, header_center=None):
        if self.closed or not expanded:
            return
        geometry = layout_details(bounds, ui_scale, True)
        scroll = layout_details_scroll(
            geometry.bounds, geometry.scale, self.scroll_offset,
            self.card.measure_details_text, header_center,
            self._tags_for_record(), self.tag_editing, self.tag_draft,
            self._has_preview())
        self.scroll_offset = scroll.scroll_offset
        if (scroll.max_scroll and scroll.viewport[2] > 0
                and scroll.viewport[3] > 0):
            self.scroll_viewport.prepare(scroll.viewport)

    def draw(self, bounds, ui_scale, expanded, header_center=None):
        if self.closed:
            return
        geometry = layout_details(bounds, ui_scale, expanded, header_center)
        x, y, width, height = geometry.bounds
        scale = geometry.scale
        if width <= 0 or height <= 0 or scale <= 0:
            return
        card = self.card
        card.draw_details_fill(
            geometry.bounds, (*self.panel_fill, 1.0), 0.0)
        self._draw_chevron(geometry, expanded)
        if not expanded:
            return

        content = layout_details_content(
            geometry.bounds, scale, self.applied,
            card.measure_details_text, header_center,
            self._tags_for_record(), self.tag_editing, self.tag_draft,
            self._has_preview())
        title_color = self.panel_text
        label_color = self.colors.get("regular_text", self.panel_text)
        record = self.record
        card.draw_details_text(
            (record["name"] if record else
             "—" if self.data_mode else "Blender Dark"),
            content.title, 19 * scale,
            title_color, "title",
            max_width=content.favorite[0] - content.title[0] - 10 * scale)
        star_size = 22 * scale
        favorite_center = (
            content.favorite[0] + content.favorite[2] / 2,
            content.favorite[1] + content.favorite[3] / 2)
        card.draw_details_icon(
            "star-filled" if self._is_favorite(record) else "star",
            (favorite_center[0] - star_size / 2,
                     favorite_center[1] - star_size / 2,
                     star_size, star_size),
            title_color if (
                not self.data_mode or self._is_favorite(record))
            else self.colors.get("list_item", label_color))

        scroll = layout_details_scroll(
            geometry.bounds, scale, self.scroll_offset,
            card.measure_details_text, header_center,
            self._tags_for_record(), self.tag_editing, self.tag_draft,
            self._has_preview())
        self.scroll_offset = scroll.scroll_offset
        content = layout_details_content(
            scroll.content_bounds, scale, self.applied,
            card.measure_details_text,
            header_center + scroll.scroll_offset
            if header_center is not None else None,
            self._tags_for_record(), self.tag_editing, self.tag_draft,
            self._has_preview())
        draw_content = lambda: self._draw_scroll_content(
            scroll.content_bounds, content, label_color, title_color, scale)
        if scroll.max_scroll:
            self.scroll_viewport.draw(scroll.viewport, draw_content)
        else:
            draw_content()
        self._draw_actions(
            layout_details_content(
                geometry.bounds, scale, self.applied,
                card.measure_details_text, header_center,
                self._tags_for_record(), self.tag_editing,
                self.tag_draft, self._has_preview()).actions,
            bounds, title_color, scale)

    def _draw_scroll_content(
            self, bounds, content, label_color, title_color, scale):
        card = self.card
        record = self.record or {}
        if content.preview is not None:
            draw_preview = getattr(card, "draw_theme_preview", None)
            if callable(draw_preview) and self._inside(bounds, content.preview):
                draw_preview(record, content.preview)
        palette = record.get("palette", {})
        semantic = palette.get("palette", {})
        colors = tuple(
            semantic[role][:3] for role in PALETTE_ROLES
            if isinstance(semantic.get(role), (tuple, list))
            and len(semantic[role]) in (3, 4)
            and all(isinstance(channel, (int, float)) for channel in semantic[role])
        )
        if not colors and not self.data_mode:
            colors = PALETTE
        for rect, color in zip(content.palette, colors):
            if self._inside(bounds, rect):
                card.draw_details_fill(
                    rect, tuple(color[:3]), min(7 * scale, rect[3] / 2))

        self._draw_value_field(
            bounds, content.name_label, content.name_box,
            "Name", record.get(
                "name", "—" if self.data_mode else "Blender Dark"),
            label_color, self.field_text, scale)
        if self.data_mode:
            tag_anchor = (
                content.tag_editor or
                (content.tags[0] if content.tags else content.tag_add))
            self._draw_group_label(
                bounds, content.tags_label, tag_anchor[1], tag_anchor[3],
                "Tags", label_color, scale)
            self._draw_custom_tags(
                bounds, content, self._tags_for_record(),
                title_color, scale)
            return
        if self._draw_group_label(
                bounds, content.tags_label, content.tags[0][1],
                content.tags[0][3], "Tags", label_color, scale):
            for rect, remove, tag in zip(
                    content.tags, content.tag_remove, ("blender", "dark")):
                if self._inside(bounds, rect):
                    card.draw_details_fill(
                        rect, self.button_fill,
                        widget_radius_for(card, "regular", rect[3]))
                    close_center = (
                        remove[0] + remove[2] / 2,
                        remove[1] + remove[3] / 2)
                    card.draw_details_text(
                        tag, (rect[0] + 8 * scale, close_center[1]),
                        12 * scale, title_color,
                        max_width=max(
                            0.0, remove[0] - rect[0] - 12 * scale),
                        center_y=close_center[1])
                    card.draw_details_icon(
                        "close", remove, title_color)
            if self._inside(bounds, content.tag_add):
                card.draw_details_fill(
                    content.tag_add,
                    self.colors.get("tool_inner", self.button_fill),
                    widget_radius_for(card, "regular", content.tag_add[3]))
                icon_size = 16 * scale
                card.draw_details_icon(
                    "plus", (
                        content.tag_add[0] +
                        (content.tag_add[2] - icon_size) / 2,
                        content.tag_add[1] +
                        (content.tag_add[3] - icon_size) / 2,
                        icon_size, icon_size),
                    self.colors.get("tool_text", title_color))


    def _draw_custom_tags(self, bounds, content, tags, color, scale):
        card = self.card
        for rect, remove, tag in zip(
                content.tags, content.tag_remove, tags):
            if not self._inside(bounds, rect):
                continue
            card.draw_details_fill(
                rect, self.button_fill,
                widget_radius_for(card, "regular", rect[3]))
            center_y = rect[1] + rect[3] / 2
            card.draw_details_text(
                tag, (rect[0] + 8 * scale, center_y),
                12 * scale, color,
                max_width=max(0.0, remove[0] - rect[0] - 12 * scale),
                center_y=center_y)
            card.draw_details_icon("close", remove, color)
        if content.tag_editor and self._inside(bounds, content.tag_editor):
            editor = content.tag_editor
            card.draw_details_fill(
                editor, self.field_selected,
                widget_radius_for(card, "field", editor[3]))
            draft = self.tag_draft
            shown = (draft[:self.tag_cursor] + "|" +
                     draft[self.tag_cursor:]) if draft else ""
            card.draw_details_text(
                shown, (editor[0] + 8 * scale,
                        editor[1] + editor[3] / 2),
                12 * scale,
                self.colors.get("field_text_selected", color),
                max_width=max(0.0, editor[2] - 16 * scale),
                center_y=editor[1] + editor[3] / 2)
        elif (content.tag_add[2] > 0 and self._inside(bounds, content.tag_add)):
            card.draw_details_fill(
                content.tag_add,
                self.colors.get("tool_inner", self.button_fill),
                widget_radius_for(card, "regular", content.tag_add[3]))
            icon_size = 16 * scale
            card.draw_details_icon(
                "plus", (
                    content.tag_add[0] +
                    (content.tag_add[2] - icon_size) / 2,
                    content.tag_add[1] +
                    (content.tag_add[3] - icon_size) / 2,
                icon_size, icon_size),
                self.colors.get("tool_text", color))

    def _has_preview(self):
        if not self.data_mode or self.record is None:
            return False
        state_for = getattr(self.card, "state_for", None)
        if callable(state_for):
            return state_for(self.record).preview_texture is not None
        return bool(self.record.get("pixels"))

    def set_record(self, record):
        if record is not self.record:
            self.record = record
            self.scroll_offset = 0.0

    @staticmethod
    def _inside(bounds, rect):
        x, y, width, height = bounds
        rx, ry, rw, rh = rect
        return (rw > 0 and rh > 0 and rx >= x and ry >= y
                and rx + rw <= x + width and ry + rh <= y + height)

    def _draw_group_label(
            self, bounds, position, box_y, box_height, label, color, scale):
        if (box_y < bounds[1]
                or box_y + box_height > bounds[1] + bounds[3]):
            return False
        if not (bounds[1] <= position[1] <= bounds[1] + bounds[3]):
            return False
        self.card.draw_details_text(
            label, position, 12 * scale, color,
            max_width=max(0.0, bounds[0] + bounds[2] - position[0] -
                          18 * scale))
        return True

    def _draw_value_field(
            self, bounds, label_position, box, label, value,
            label_color, value_color, scale):
        if (not self._inside(bounds, box)
                or not bounds[1] <= label_position[1]
                <= bounds[1] + bounds[3]):
            return
        card = self.card
        card.draw_details_text(
            label, label_position, 12 * scale, label_color,
            max_width=box[2])
        card.draw_details_fill(
            box, self.field_fill, widget_radius_for(card, "field", box[3]))
        card.draw_details_text(
            value, (box[0] + 12 * scale, box[1] + box[3] / 2),
            13 * scale, value_color,
            max_width=max(0.0, box[2] - 24 * scale),
            center_y=box[1] + box[3] / 2)

    def _draw_actions(self, actions, bounds, color, scale):
        for rect, kind in zip(actions, ("apply", "duplicate", "delete")):
            if self._inside(bounds, rect):
                enabled = (
                    kind != "apply" or not self.data_mode or
                    (self.record is not None
                     and _has_digest_signature(self.record)))
                if kind == "apply":
                    fill = self.button_selected
                    self.card.draw_details_fill(
                        rect, fill,
                        widget_radius_for(self.card, "regular", rect[3]))
                    if self.applied:
                        icon_size = min(22 * scale, rect[2], rect[3])
                        icon_color = self.colors.get(
                            "regular_text_selected", self.button_text)
                        self.card.draw_details_icon(
                            "check", (
                                rect[0] + (rect[2] - icon_size) / 2,
                                rect[1] + (rect[3] - icon_size) / 2,
                                icon_size, icon_size), icon_color)
                    else:
                        icon_color = self.colors.get(
                            "regular_text_selected", self.button_text)
                        icon_size = min(16 * scale, rect[3])
                        self.card.draw_details_icon(
                            "check", (
                                rect[0] + 12 * scale,
                                rect[1] + (rect[3] - icon_size) / 2,
                                icon_size, icon_size), icon_color)
                        self.card.draw_details_text(
                            "Apply", (rect[0] + 34 * scale,
                                      rect[1] + rect[3] / 2),
                            12 * scale, icon_color,
                            center_y=rect[1] + rect[3] / 2,
                            max_width=max(0.0, rect[2] - 42 * scale))
                else:
                    self.card.draw_details_fill(
                        rect, self.button_fill,
                        widget_radius_for(self.card, "regular", rect[3]))
                    self._draw_action_icon(rect, kind, color, scale)

    def action_hit(self, event, bounds, ui_scale, expanded, header_center=None):
        if (self.closed or not self.data_mode or self.record is None
                or event.type != "LEFTMOUSE" or event.value != "PRESS"):
            return None
        geometry = layout_details(bounds, ui_scale, expanded, header_center)
        content = layout_details_content(
            geometry.bounds, geometry.scale, self.applied,
            self.card.measure_details_text, header_center)
        x, y = event.mouse_region_x, event.mouse_region_y
        for rect, action in zip(
                content.actions[1:], ("duplicate", "delete")):
            if (self._inside(bounds, rect)
                    and rect[0] <= x < rect[0] + rect[2]
                    and rect[1] <= y < rect[1] + rect[3]):
                return action
        return None

    def _draw_action_icon(self, rect, kind, color, scale):
        x, y, width, height = rect
        icon = {
            "apply": "check",
            "duplicate": "copy",
            "delete": "trash",
        }[kind]
        icon_size = 22 * scale
        self.card.draw_details_icon(
            icon,
            (x + (width - icon_size) / 2,
             y + (height - icon_size) / 2, icon_size, icon_size),
            color)

    def _draw_chevron(self, geometry, expanded):
        icon = "chevron-right" if expanded else "chevron-left"
        draw_chevron_button(
            self.card, geometry.toggle,
            (self.button_selected if expanded else self.button_fill),
            (self.colors.get("regular_text_selected", self.button_text)
             if expanded else self.button_text),
            icon, geometry.scale)
        if expanded:
            y = geometry.toggle[1]
            height = geometry.toggle[3]
            title_x = (
                geometry.bounds[0] + DETAILS_CONTENT_INSET * geometry.scale)
            self.card.draw_details_text(
                "Details", (title_x, 0),
                12 * geometry.scale, self.panel_text,
                max_width=max(
                    0.0, geometry.bounds[0] + geometry.bounds[2] -
                    18 * geometry.scale - title_x),
                center_y=y + height / 2)

    def handle_event(
            self, event, bounds, ui_scale, expanded, header_center=None):
        if self.closed:
            return False, False
        geometry = layout_details(bounds, ui_scale, expanded, header_center)
        x, y = event.mouse_region_x, event.mouse_region_y
        px, py, width, height = geometry.bounds
        in_panel = px <= x < px + width and py <= y < py + height
        if event.type in {"WHEELUPMOUSE", "WHEELDOWNMOUSE"} and expanded:
            _geometry, scroll, _content = self._tag_content_geometry(
                bounds, ui_scale, expanded, header_center)
            self.scroll_offset = scroll.scroll_offset
            vx, vy, vw, vh = scroll.viewport
            if vx <= x < vx + vw and vy <= y < vy + vh:
                step = DETAILS_SCROLL_STEP * geometry.scale
                offset = (scroll.scroll_offset - step
                          if event.type == "WHEELUPMOUSE"
                          else scroll.scroll_offset + step)
                self.scroll_offset = min(max(0.0, offset), scroll.max_scroll)
                return True, self.scroll_offset != scroll.scroll_offset
        if event.type != "LEFTMOUSE" or event.value != "PRESS":
            return False, False
        if toggle_hit(geometry, x, y):
            return True, True
        if in_panel:
            return True, False
        return False, False

    def _is_favorite(self, record):
        return (record is not None and self.favorites is not None
                and any(self.favorites.contains(path)
                        for path in record.get(
                            "aliases", (record["filepath"],))))

    def favorite_hit(
            self, event, bounds, ui_scale, expanded, header_center=None):
        if (self.closed or not self.data_mode or self.record is None
                or event.type != "LEFTMOUSE" or event.value != "PRESS"):
            return False
        geometry = layout_details(bounds, ui_scale, expanded, header_center)
        content = layout_details_content(
            geometry.bounds, geometry.scale, self.applied,
            self.card.measure_details_text, header_center)
        if not self._inside(bounds, content.favorite):
            return False
        x, y = event.mouse_region_x, event.mouse_region_y
        left, bottom, width, height = content.favorite
        return left <= x < left + width and bottom <= y < bottom + height

    def _tags_for_record(self):
        if not self.data_mode or self.tags is None or self.record is None:
            return () if self.data_mode else None
        paths = self.record.get(
            "aliases", (self.record["filepath"],))
        if hasattr(self.tags, "get_many"):
            return self.tags.get_many(paths)
        tags, seen = [], set()
        for path in paths:
            for tag in self.tags.get(path):
                if tag.casefold() not in seen:
                    tags.append(tag)
                    seen.add(tag.casefold())
        return tuple(tags)

    def _tag_content_geometry(
            self, bounds, ui_scale, expanded, header_center=None):
        geometry = layout_details(bounds, ui_scale, expanded, header_center)
        tags = self._tags_for_record()
        scroll = layout_details_scroll(
            geometry.bounds, geometry.scale, self.scroll_offset,
            self.card.measure_details_text, header_center, tags,
            self.tag_editing, self.tag_draft, self._has_preview())
        content = layout_details_content(
            scroll.content_bounds, geometry.scale, self.applied,
            self.card.measure_details_text,
            header_center + scroll.scroll_offset
            if header_center is not None else None,
            tags, self.tag_editing, self.tag_draft, self._has_preview())
        return geometry, scroll, content

    def tag_control_hit(
            self, event, bounds, ui_scale, expanded, header_center=None):
        if (self.closed or not self.data_mode or self.record is None
                or self.tag_editing or event.type != "LEFTMOUSE"
                or event.value != "PRESS"):
            return None
        _geometry, scroll, content = self._tag_content_geometry(
            bounds, ui_scale, expanded, header_center)
        x, y = event.mouse_region_x, event.mouse_region_y
        if not (scroll.viewport[0] <= x < scroll.viewport[0] + scroll.viewport[2]
                and scroll.viewport[1] <= y
                < scroll.viewport[1] + scroll.viewport[3]):
            return None
        for index, rect in enumerate(content.tag_remove):
            rx, ry, rw, rh = rect
            if rw > 0 and rh > 0 and rx <= x < rx + rw and ry <= y < ry + rh:
                return "remove", self._tags_for_record()[index]
        add = content.tag_add
        if add[2] > 0 and add[3] > 0 and (
                add[0] <= x < add[0] + add[2]
                and add[1] <= y < add[1] + add[3]):
            return "add", None
        return None

    def start_tag_edit(self):
        self.tag_editing = True
        self.tag_draft = ""
        self.tag_cursor = 0

    def cancel_tag_edit(self):
        self.tag_editing = False
        self.tag_draft = ""
        self.tag_cursor = 0

    def handle_tag_edit_event(
            self, event, bounds, ui_scale, expanded, grid,
            header_center=None):
        if not self.tag_editing or self.closed:
            return False, False
        if event.type == "ESC" and event.value == "PRESS":
            self.cancel_tag_edit()
            self.tag_error = None
            return True, True
        if event.value == "PRESS" and event.type in {
                "RET", "NUMPAD_ENTER"}:
            grid.add_tag(self.record, self.tag_draft)
            self.tag_error = grid.tag_error
            if self.tag_error:
                self.tag_error_kind = grid.tag_error_kind
                return True, True
            self.cancel_tag_edit()
            self.record = grid.selected_record
            self.tag_error_kind = None
            return True, True
        if event.value != "PRESS":
            return False, False
        key = event.type
        if key == "LEFT_ARROW":
            old = self.tag_cursor
            self.tag_cursor = max(0, old - 1)
            return True, old != self.tag_cursor
        if key == "RIGHT_ARROW":
            old = self.tag_cursor
            self.tag_cursor = min(len(self.tag_draft), old + 1)
            return True, old != self.tag_cursor
        if key == "HOME":
            changed = self.tag_cursor != 0
            self.tag_cursor = 0
            return True, changed
        if key == "END":
            changed = self.tag_cursor != len(self.tag_draft)
            self.tag_cursor = len(self.tag_draft)
            return True, changed
        if key == "BACK_SPACE":
            if not self.tag_cursor:
                return True, False
            self.tag_draft = (
                self.tag_draft[:self.tag_cursor - 1] +
                self.tag_draft[self.tag_cursor:])
            self.tag_cursor -= 1
            return True, True
        if key == "DEL":
            if self.tag_cursor >= len(self.tag_draft):
                return True, False
            self.tag_draft = (
                self.tag_draft[:self.tag_cursor] +
                self.tag_draft[self.tag_cursor + 1:])
            return True, True
        char = getattr(event, "unicode", "")
        if (char and char.isprintable()
                and not getattr(event, "ctrl", False)
                and not getattr(event, "alt", False)):
            self.tag_draft = (
                self.tag_draft[:self.tag_cursor] + char +
                self.tag_draft[self.tag_cursor:])
            self.tag_cursor += len(char)
            return True, True
        if event.type in {
                "LEFTMOUSE", "RIGHTMOUSE", "MIDDLEMOUSE",
                "BUTTON4MOUSE", "BUTTON5MOUSE"}:
            if event.type != "LEFTMOUSE":
                self.cancel_tag_edit()
                return True, True
            _geometry, scroll, content = self._tag_content_geometry(
                bounds, ui_scale, expanded, header_center)
            editor = content.tag_editor
            x, y = event.mouse_region_x, event.mouse_region_y
            if editor and (
                    editor[0] <= x < editor[0] + editor[2]
                    and editor[1] <= y < editor[1] + editor[3]
                    and scroll.viewport[0] <= x
                    < scroll.viewport[0] + scroll.viewport[2]
                    and scroll.viewport[1] <= y
                    < scroll.viewport[1] + scroll.viewport[3]):
                relative = max(0.0, x - editor[0] - 8 * ui_scale)
                self.tag_cursor = min(
                    range(len(self.tag_draft) + 1),
                    key=lambda index: abs(
                        self.card.measure_details_text(
                            self.tag_draft[:index], 12 * ui_scale, "tag")[0]
                        - relative))
                return True, False
            self.cancel_tag_edit()
            return True, True
        return True, False

    def apply_hit(self, event, bounds, ui_scale, expanded, header_center=None):
        if (self.closed or self.applied or not self.data_mode
                or event.type != "LEFTMOUSE" or event.value != "PRESS"):
            return False
        geometry = layout_details(bounds, ui_scale, expanded, header_center)
        content = layout_details_content(
            geometry.bounds, geometry.scale, self.applied,
            self.card.measure_details_text, header_center)
        apply_rect = content.actions[0]
        if (not self._inside(bounds, apply_rect)
                or self.data_mode and (
                    self.record is None or
                    not _has_digest_signature(self.record))):
            return False
        x, y = event.mouse_region_x, event.mouse_region_y
        sx, sy, width, height = apply_rect
        return sx <= x < sx + width and sy <= y < sy + height

    def close(self):
        if self.closed:
            return
        self.closed = True
        try:
            self.scroll_viewport.close()
        finally:
            self.card = None


def _has_digest_signature(record):
    signature = record.get("signature", "")
    digest, separator, remainder = signature.partition(":")
    try:
        return (
            bool(separator) and bool(remainder.partition(":")[0]) and
            len(digest) == 64 and len(bytes.fromhex(digest)) == 32)
    except (AttributeError, TypeError, ValueError):
        return False
