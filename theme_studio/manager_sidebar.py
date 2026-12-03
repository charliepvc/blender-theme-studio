"""Scrollable, visual-only navigation rail for the floating theme manager."""

from dataclasses import dataclass

from .manager_details import CHEVRON_HIT_SIZE, draw_chevron_button
from .manager_card import widget_radius_for
from .manager_viewport import OffscreenViewport

SIDEBAR_WIDTH = 180.0
SIDEBAR_COLLAPSED_WIDTH = 32.0
SIDEBAR_DIVIDER = 1.0
SIDEBAR_SCROLL_STEP = 48.0

_NAV_ITEMS = (
    ("grid", "All Themes", "24"),
    ("star", "Favorites", "6"),
    ("clock", "Recent", "4"),
)
_TAG_ITEMS = (
    ("blender", "8"), ("dark", "12"),
    ("light", "4"), ("colorful", "5"),
)
_COLLECTION_ITEMS = (
    ("Base", "6"), ("Terminal", "8"), ("Personal", "3"),
)
_BUTTONS = {
    "LEFTMOUSE", "MIDDLEMOUSE", "RIGHTMOUSE", "BUTTON4MOUSE",
    "BUTTON5MOUSE", "BUTTON6MOUSE", "BUTTON7MOUSE",
}
_WHEELS = {
    "WHEELUPMOUSE", "WHEELDOWNMOUSE", "WHEELINMOUSE", "WHEELOUTMOUSE",
}


@dataclass(frozen=True)
class SidebarRow:
    kind: str
    icon: str | None
    label: str
    count: str | None
    bounds: tuple[float, float, float, float]


@dataclass(frozen=True)
class SidebarGeometry:
    bounds: tuple[float, float, float, float]
    toggle: tuple[float, float, float, float]
    settings: tuple[float, float, float, float]
    viewport: tuple[float, float, float, float]
    content_bounds: tuple[float, float, float, float]
    content_height: float
    max_scroll: float
    scroll_offset: float
    collapsed: bool
    separator: tuple[float, float, float, float] | None
    rows: tuple[SidebarRow, ...]


def layout_sidebar(
        bounds, ui_scale, collapsed=False, scroll_offset=0.0,
        header_center=None, theme_count=None, favorite_count=None,
        tag_counts=None, tags_collapsed=False):
    x, y, width, height = bounds
    scale = max(0.0, ui_scale)
    top = y + height
    toggle_size = min(CHEVRON_HIT_SIZE * scale, width, height)
    toggle_x = (
        x + width - 34 * scale if width > 34 * scale
        else x + max(0.0, (width - toggle_size) / 2))
    toggle_side = round(toggle_size)
    center_y = (
        top - 40 * scale if header_center is None else header_center)
    min_center = y + toggle_side / 2
    max_center = max(min_center, top - toggle_side / 2)
    center_y = min(max(center_y, min_center), max_center)
    toggle = (
        round(toggle_x), round(center_y - toggle_side / 2),
        toggle_side, toggle_side)
    settings_height = min(32 * scale, height)
    settings_width = min(
        width, max(0.0, width - 16 * scale) if not collapsed else width)
    settings = (
        x + (width - settings_width) / 2,
        y + min(8 * scale, max(0.0, height - settings_height)),
        settings_width if theme_count is None else 0.0,
        settings_height if theme_count is None else 0.0)
    empty = (x, y, width, 0.0)
    if collapsed or width < 120 * scale or height <= 104 * scale:
        return SidebarGeometry(
            bounds, toggle, settings, empty, empty, 0.0, 0.0,
            max(0.0, scroll_offset), collapsed, None, ())

    viewport_top = toggle[1] - 3 * scale
    viewport_bottom = y + 41 * scale
    viewport = (
        x, viewport_bottom, width,
        max(0.0, viewport_top - viewport_bottom))
    content_height, rows, separator = _layout_rows(
        x, viewport[1] + viewport[3], width, scale, theme_count,
        favorite_count, tag_counts, tags_collapsed)
    max_scroll = max(0.0, content_height - viewport[3])
    offset = min(max(0.0, scroll_offset), max_scroll)
    content_top = viewport[1] + viewport[3] + offset
    content_bounds = (
        x, content_top - content_height, width, content_height)
    if offset:
        rows = _translate_rows(rows, content_bounds[1] -
                               (viewport[1] + viewport[3] - content_height))
        if separator is not None:
            separator = (
                separator[0], separator[1] + offset,
                separator[2], separator[3])
    return SidebarGeometry(
        bounds, toggle, settings, viewport, content_bounds, content_height,
        max_scroll, offset, False, separator, rows)


def _layout_rows(
        x, content_top, width, scale, theme_count=None, favorite_count=None,
        tag_counts=None, tags_collapsed=False):
    rows = []
    cursor = 5 * scale
    nav_items = (_NAV_ITEMS if theme_count is None else (
        ("grid", "All Themes", str(theme_count)),
        ("star", "Favorites", str(favorite_count or 0))))
    if theme_count is not None and favorite_count is None:
        nav_items = (("grid", "All Themes", str(theme_count)),)
    for icon, label, count in nav_items:
        height = 32 * scale
        rows.append(SidebarRow(
            "nav", icon, label, count,
            (x + 5 * scale, content_top - cursor - height,
             max(0.0, width - 10 * scale), height)))
        cursor += 36 * scale

    if theme_count is not None and tag_counts is None:
        return cursor + 12 * scale, tuple(rows), None
    if theme_count is not None:
        cursor += 4 * scale
        section_height = 24 * scale
        rows.append(SidebarRow(
            "section", "tag", "TAGS", None,
            (x, content_top - cursor - section_height, width, section_height)))
        cursor += 28 * scale
        if tags_collapsed:
            return cursor + 12 * scale, tuple(rows), None
        if not tag_counts:
            rows.append(SidebarRow(
                "empty", None, "No tags yet", None,
                (x + 38 * scale, content_top - cursor - 24 * scale,
                 max(0.0, width - 48 * scale), 24 * scale)))
            cursor += 28 * scale
        else:
            for label, count in sorted(
                    tag_counts.values(),
                    key=lambda item: item[0].casefold()):
                rows.append(SidebarRow(
                    "tag", None, label, str(count),
                    (x + 5 * scale, content_top - cursor - 28 * scale,
                     max(0.0, width - 10 * scale), 28 * scale)))
                cursor += 32 * scale
        return cursor + 12 * scale, tuple(rows), None

    cursor += 4 * scale
    separator = (
        x + 12 * scale, content_top - cursor - scale,
        max(0.0, width - 24 * scale), scale)
    cursor += 13 * scale

    height = 24 * scale
    rows.append(SidebarRow(
        "section", "tag", "TAGS", None,
        (x, content_top - cursor - height, width, height)))
    cursor += 28 * scale
    if not tags_collapsed:
        for label, count in _TAG_ITEMS:
            height = 24 * scale
            rows.append(SidebarRow(
                "tag", None, label, count,
                (x, content_top - cursor - height, width, height)))
            cursor += 28 * scale

    cursor += 12 * scale
    height = 24 * scale
    rows.append(SidebarRow(
        "section", "folder", "COLLECTIONS", None,
        (x, content_top - cursor - height, width, height)))
    cursor += 28 * scale
    for label, count in _COLLECTION_ITEMS:
        height = 28 * scale
        rows.append(SidebarRow(
            "collection", None, label, count,
            (x, content_top - cursor - height, width, height)))
        cursor += 32 * scale
    return cursor + 12 * scale, tuple(rows), separator


def _translate_rows(rows, dy):
    return tuple(SidebarRow(
        row.kind, row.icon, row.label, row.count,
        (row.bounds[0], row.bounds[1] + dy,
         row.bounds[2], row.bounds[3]))
        for row in rows)


class ThemeManagerSidebar:
    def __init__(self, card, panel_fill, panel_text, ui_scale,
                 theme_count=None, favorite_count=None, tag_counts=None):
        self.card = card
        self._panel_fill = tuple(panel_fill[:3])
        self._panel_text = tuple(panel_text[:3])
        self.colors = getattr(card, "theme_colors", {})
        self.ui_scale = max(0.0, ui_scale)
        self.theme_count = theme_count
        self.favorite_count = favorite_count
        self.tag_counts = tag_counts
        self.active_filter = "All Themes"
        self.active_tag = None
        self.hover_index = None
        self.scroll_viewport = OffscreenViewport(card)
        self.scroll_offset = 0.0
        self.collapsed = False
        self.tags_collapsed = True
        self.closed = False

    @property
    def panel_fill(self):
        return tuple(self.colors.get("surface", self._panel_fill)[:3])

    @property
    def panel_text(self):
        return self.colors.get("regular_text", self._panel_text)

    @property
    def active_fill(self):
        return self.colors.get("list_selected", self.panel_fill)

    @property
    def active_text(self):
        return self.colors.get("list_text_selected", self.panel_text)

    @property
    def badge_fill(self):
        return self.colors.get("field_inner", self.panel_fill)

    def layout(self, bounds, header_center=None):
        return layout_sidebar(
            bounds, self.ui_scale, self.collapsed, self.scroll_offset,
            header_center, self.theme_count, self.favorite_count,
            self.tag_counts, self.tags_collapsed)

    def prepare_resize(self, bounds, header_center=None):
        if self.closed:
            return
        geometry = self.layout(bounds, header_center)
        self.scroll_offset = geometry.scroll_offset
        self.scroll_viewport.prepare(
            geometry.viewport if geometry.max_scroll else
            (geometry.viewport[0], geometry.viewport[1],
             geometry.viewport[2], 0.0))

    def draw(self, bounds, divider_bounds=None, header_center=None):
        if self.closed:
            return
        x, y, width, height = bounds
        scale = self.ui_scale
        if width <= 0 or height <= 0:
            return
        geometry = self.layout(bounds, header_center)
        card = self.card
        card.draw_details_fill(
            bounds, (*self.panel_fill, 1.0), 0.0)
        if not self.collapsed and geometry.max_scroll:
            self.scroll_viewport.draw(
                geometry.viewport,
                lambda: self._draw_rows(
                    geometry.rows, geometry.separator, scale))
        elif not self.collapsed:
            self._draw_rows(geometry.rows, geometry.separator, scale)

        if geometry.toggle[2] >= 18 * scale and geometry.toggle[3] >= 18 * scale:
            icon = "chevron-right" if self.collapsed else "chevron-left"
            draw_chevron_button(
                card, geometry.toggle,
                (self.colors.get("regular_selected", self.panel_fill)
                 if not self.collapsed else self.colors.get(
                     "regular_inner", self.panel_fill)),
                (self.colors.get(
                    "regular_text_selected", self.panel_text)
                 if not self.collapsed else self.panel_text),
                icon, scale)
        if not self.collapsed and width >= 120 * scale:
            card.draw_details_text(
                "Library", (x + 14 * scale, 0), 12 * scale,
                self.panel_text,
                max_width=max(
                    0.0, geometry.toggle[0] - x - 22 * scale),
                center_y=geometry.toggle[1] + geometry.toggle[3] / 2)
        self._draw_settings(geometry.settings, scale)

    def _draw_rows(self, rows, separator, scale):
        card = self.card
        for row_index, row in enumerate(rows):
            x, y, width, height = row.bounds
            center_y = y + height / 2
            selected = (
                row.kind == "nav" and row.label == self.active_filter) or (
                row.kind == "tag" and self.active_tag
                and row.label.casefold() == self.active_tag.casefold())
            text_color = self.active_text if selected else self.panel_text
            if selected:
                card.draw_details_fill(
                    row.bounds, self.active_fill,
                    widget_radius_for(card, "list", row.bounds[3]))
            elif self.hover_index == row_index:
                fill, text_color, _outline, _outline_selected = (
                    card.native_hover_colors(
                        self.colors.get("list_inner", self.panel_fill),
                        self.colors.get("list_text", self.panel_text),
                        self.colors.get("list_outline_normal", self.panel_text),
                        self.colors.get("list_outline", self.panel_text)))
                card.draw_details_fill(
                    row.bounds, fill,
                    widget_radius_for(card, "list", row.bounds[3]))
            if row.kind == "section":
                icon_size = 16 * scale
                card.draw_details_icon(
                    row.icon,
                    (x + 17 * scale, center_y - icon_size / 2,
                     icon_size, icon_size), self.panel_text)
                card.draw_details_text(
                    row.label, (x + 43 * scale, center_y),
                    11 * scale, self.panel_text,
                    max_width=max(0.0, width - 72 * scale),
                    center_y=center_y)
                card.draw_details_icon(
                    ("chevron-right" if row.label == "TAGS"
                     and self.tags_collapsed else "chevron-down"),
                    (x + width - 27 * scale, center_y - 7 * scale,
                     14 * scale, 14 * scale), self.panel_text)
                continue
            if row.kind == "empty":
                card.draw_details_text(
                    row.label, (x, center_y), 12 * scale,
                    self.panel_text, center_y=center_y,
                    max_width=width)
                continue
            if not selected and self.hover_index != row_index:
                card.draw_details_fill(
                    row.bounds,
                    self.colors.get("list_inner", self.panel_fill),
                    widget_radius_for(card, "list", row.bounds[3]))

            if row.icon:
                icon_size = 18 * scale
                card.draw_details_icon(
                    row.icon,
                    (x + 12 * scale, center_y - icon_size / 2,
                     icon_size, icon_size), self.panel_text)
            label_x = x + 38 * scale
            count_width = 22 * scale if row.count else 0.0
            count_x = x + width - 10 * scale - count_width
            if row.count:
                badge_size = round(22 * scale)
                badge = (
                    round(count_x), round(center_y - badge_size / 2),
                    badge_size, badge_size)
                card.draw_details_fill(
                    badge, self.badge_fill,
                    widget_radius_for(card, "regular", badge[3]))
                card.draw_details_text(
                    row.count, (badge[0] + badge_size / 2,
                                badge[1] + badge_size / 2),
                    11 * scale, text_color,
                    max_width=badge_size - 4 * scale,
                    center_x=badge[0] + badge_size / 2,
                    center_y=badge[1] + badge_size / 2)
            text_size = 13 * scale if row.kind == "nav" else 12 * scale
            max_text_width = max(0.0, count_x - 8 * scale - label_x)
            if row.kind == "tag":
                text_width, _ = card._measure(
                    row.label, text_size, "tag")
                pill_width = min(
                    max_text_width,
                    text_width + 16 * scale)
                pill = (
                    label_x, center_y - 11 * scale,
                    max(0.0, pill_width), 22 * scale)
                card.draw_details_fill(
                    pill, self.badge_fill,
                    widget_radius_for(card, "regular", pill[3]))
                card.draw_details_text(
                    row.label, (label_x + pill_width / 2, center_y),
                    text_size, text_color,
                    max_width=max_text_width,
                    center_x=label_x + pill_width / 2,
                    center_y=center_y)
            else:
                card.draw_details_text(
                    row.label, (label_x, center_y), text_size,
                    text_color, max_width=max_text_width,
                    center_y=center_y)
        if separator:
            self.card.draw_details_fill(separator, self.badge_fill, 0.0)

    def _draw_settings(self, bounds, scale):
        x, y, width, height = bounds
        if width < 18 * scale or height < 18 * scale:
            return
        size = min(18 * scale, width, height)
        if size <= 0:
            return
        center_y = y + height / 2
        icon_x = x + min(10 * scale, max(0.0, (width - size) / 2))
        self.card.draw_details_icon(
            "settings", (icon_x, center_y - size / 2,
                         size, size), self.panel_text)
        if not self.collapsed and width >= 70 * scale:
            self.card.draw_details_text(
                "Settings", (x + 38 * scale, center_y),
                13 * scale, self.panel_text,
                max_width=max(0.0, width - 48 * scale),
                center_y=center_y)

    def handle_event(self, event, bounds, header_center=None):
        if self.closed:
            return False, False
        geometry = self.layout(bounds, header_center)
        x, y, width, height = geometry.bounds
        mouse_x = getattr(event, "mouse_region_x", None)
        mouse_y = getattr(event, "mouse_region_y", None)
        if (event.type == "MOUSEMOVE" and mouse_x is not None
                and mouse_y is not None and not (
                    x <= mouse_x < x + width and y <= mouse_y < y + height)):
            changed = self.hover_index is not None
            self.hover_index = None
            return False, changed
        if mouse_x is None or mouse_y is None or not (
                x <= mouse_x < x + width and y <= mouse_y < y + height):
            return False, False
        if event.type in _BUTTONS:
            if (event.type == "LEFTMOUSE" and event.value == "PRESS"
                    and _inside(geometry.toggle, mouse_x, mouse_y)):
                self.collapsed = not self.collapsed
                return True, True
            if (event.type == "LEFTMOUSE" and event.value == "PRESS"
                    and self.theme_count is not None
                    and not self.collapsed
                    and _inside(geometry.viewport, mouse_x, mouse_y)):
                for row in geometry.rows:
                    if (row.kind == "nav"
                            and _inside(row.bounds, mouse_x, mouse_y)):
                        changed = row.label != self.active_filter
                        self.active_filter = row.label
                        return True, changed
                    if (row.kind == "section" and row.label == "TAGS"
                            and _inside(row.bounds, mouse_x, mouse_y)):
                        self.tags_collapsed = not self.tags_collapsed
                        return True, True
                    if row.kind == "tag" and _inside(
                            row.bounds, mouse_x, mouse_y):
                        selected = (
                            None if self.active_tag
                            and self.active_tag.casefold() == row.label.casefold()
                            else row.label)
                        changed = selected != self.active_tag
                        self.active_tag = selected
                        return True, changed
            return True, False
        if event.type == "MOUSEMOVE":
            hover = next(
                (index for index, row in enumerate(geometry.rows)
                 if _inside(row.bounds, mouse_x, mouse_y)), None)
            changed = hover != self.hover_index
            self.hover_index = hover
            return True, changed
        if event.type in _WHEELS:
            if (not self.collapsed
                    and _inside(geometry.viewport, mouse_x, mouse_y)):
                step = SIDEBAR_SCROLL_STEP * self.ui_scale
                offset = (
                    self.scroll_offset - step if event.type == "WHEELUPMOUSE"
                    else self.scroll_offset + step)
                offset = min(max(0.0, offset), geometry.max_scroll)
                changed = offset != self.scroll_offset
                self.scroll_offset = offset
                return True, changed
            return True, False
        return False, False

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.scroll_viewport.close()
        self.card = None


def _inside(rect, x, y):
    left, bottom, width, height = rect
    return left <= x < left + width and bottom <= y < bottom + height
