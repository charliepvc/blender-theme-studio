"""Static title and gallery controls for the floating manager."""

from dataclasses import dataclass

from .manager_card import widget_radius_for


CONTROL_HEIGHT = 34.0
GAP = 10.0
PADDING = 18.0
HEADER_HEIGHT = CONTROL_HEIGHT + 2 * 14.0
COMPACT_HEADER_HEIGHT = 2 * CONTROL_HEIGHT + 3 * GAP


def _pixel_rect(rect):
    x, y, width, height = rect
    left, bottom = round(x), round(y)
    right, top = round(x + width), round(y + height)
    return left, bottom, right - left, top - bottom


def _square_rect(x, y, size):
    side = round(size)
    return round(x), round(y), side, side


@dataclass(frozen=True)
class ToolbarGeometry:
    header: tuple[float, float, float, float]
    search: tuple[float, float, float, float]
    tags: tuple[float, float, float, float]
    sort: tuple[float, float, float, float]
    compact: bool
    show_controls: bool


def layout_toolbar(bounds, ui_scale):
    x, y, width, height = bounds
    scale = max(0.0, ui_scale)
    compact = width < 520 * scale
    inset = min(PADDING * scale, width / 2)
    available = max(0.0, width - 2 * inset)
    button_width = CONTROL_HEIGHT * scale
    one_row = available >= (
        2 * button_width + 2 * GAP * scale + 100 * scale)
    two_rows = compact and not one_row
    header_height = min(height, (
        COMPACT_HEADER_HEIGHT if two_rows else HEADER_HEIGHT) * scale)
    header = (x, y + height - header_height, width, header_height)
    left = x + inset
    right = x + width - inset
    row_y = header[1] + (
        GAP * scale if two_rows else
        max(0.0, (header_height - CONTROL_HEIGHT * scale) / 2))
    show_controls = (
        available >= (2 * button_width + GAP * scale + 100 * scale)
        and header_height >= (
            COMPACT_HEADER_HEIGHT if two_rows else HEADER_HEIGHT) * scale)
    if two_rows:
        search = (left, row_y + CONTROL_HEIGHT * scale + GAP * scale,
                  available, CONTROL_HEIGHT * scale)
        tags = _square_rect(left, row_y, button_width)
        sort = _square_rect(
            left + button_width + GAP * scale, row_y, button_width)
    else:
        search_width = max(
            0.0, available - 2 * button_width - 2 * GAP * scale)
        search = (left, row_y, search_width, CONTROL_HEIGHT * scale)
        tags = _square_rect(
            left + search_width + GAP * scale, row_y, button_width)
        sort = _square_rect(
            tags[0] + button_width + GAP * scale, row_y, button_width)
    if not show_controls:
        search = tags = sort = (x, y, 0.0, 0.0)
    return ToolbarGeometry(
        header, search, tags, sort, compact, show_controls)


class ThemeManagerToolbar:
    def __init__(self, card, fill, text, ui_scale, grid=None):
        self.card = card
        self.fill = tuple(fill)
        self.text = tuple(text)
        self.colors = getattr(card, "theme_colors", {})
        self.ui_scale = ui_scale
        self.grid = grid
        self.query = ""
        self.cursor = 0
        self.search_focused = False
        self.sort_descending = False
        self.sort_open = False
        self.sort_highlight = 0
        self.tag_open = False
        self.tag_highlight = 0
        self.tag_scroll = 0
        self.hover = None

    @property
    def _has_data(self):
        return self.grid is not None and self.grid.all_records is not None

    def geometry(self, bounds):
        return layout_toolbar(bounds, self.ui_scale)

    def draw(self, bounds):
        geometry = self.geometry(bounds)
        scale = self.ui_scale
        card = self.card
        if not geometry.show_controls:
            return
        field_fill = self.colors.get("field_inner", self.fill)
        field_text = self.colors.get("field_text", self.text)
        field_text_selected = self.colors.get(
            "field_text_selected", field_text)
        active_fill = self.colors.get("field_selected", self.fill)
        toggle_fill = self.colors.get("toggle_inner", self.fill)
        toggle_text = self.colors.get("toggle_text", self.text)
        toggle_selected = self.colors.get("toggle_selected", toggle_fill)
        toggle_selected_text = self.colors.get(
            "toggle_text_selected", toggle_text)
        card.draw_details_fill(
            geometry.search,
            active_fill if self.search_focused else field_fill,
            widget_radius_for(card, "field", geometry.search[3]))
        for name, rect, icon, active in (
                ("tags", geometry.tags, "filter",
                 bool(self._has_data and self.grid.tag_filter) or self.tag_open),
                ("sort", geometry.sort, "sort", self.sort_open)):
            fill = toggle_selected if active else toggle_fill
            text = toggle_selected_text if active else toggle_text
            if self.hover == name and not active:
                fill, text, _outline, _outline_selected = (
                    card.native_hover_colors(
                        toggle_fill, toggle_text,
                        self.colors.get("toggle_outline", toggle_text),
                        self.colors.get(
                            "toggle_outline_selected", toggle_text)))
            card.draw_details_fill(
                rect, fill, widget_radius_for(card, "toggle", rect[3]))
            self._draw_icon_button(rect, icon, text, scale)
        if self.search_focused and self._has_data:
            x, y, width, height = geometry.search
            card.draw_details_lines(
                ((x, y), (x + width, y), (x + width, y + height),
                 (x, y + height), (x, y)),
                self.colors.get(
                    "field_outline_selected",
                    self.colors.get("field_outline", self.text)),
                max(1.0, scale))
        query_label = self.query
        if self.search_focused and self.query:
            query_label = (
                self.query[:self.cursor] + "|" + self.query[self.cursor:])
        elif not self.query:
            query_label = "Search themes..."
        self._draw_control(
            geometry.search, "search", query_label, scale,
            text=(field_text_selected if self.search_focused else field_text))
    def _draw_control(self, rect, icon, label, scale, text=None):
        card = self.card
        icon_size = 16 * scale
        card.draw_details_icon(icon, _pixel_rect((
            rect[0] + 10 * scale,
            rect[1] + (rect[3] - icon_size) / 2,
            icon_size, icon_size)), text)
        card.draw_details_text(
            label, (rect[0] + 34 * scale, rect[1] + rect[3] / 2),
            12 * scale, text,
            center_y=rect[1] + rect[3] / 2,
            max_width=max(0.0, rect[2] - 42 * scale))

    def _draw_icon_button(self, rect, icon, color, scale):
        icon_size = min(16 * scale, rect[2], rect[3])
        self.card.draw_details_icon(
            icon, _pixel_rect((
                rect[0] + (rect[2] - icon_size) / 2,
                rect[1] + (rect[3] - icon_size) / 2,
                icon_size, icon_size)), color)

    def handle_event(self, event, bounds, gallery_bounds=None):
        if event.type == "MOUSEMOVE":
            geometry = self.geometry(bounds)
            x, y = event.mouse_region_x, event.mouse_region_y
            if self.tag_open and gallery_bounds is not None:
                menu = self.tag_menu_bounds(bounds, gallery_bounds)
                for offset, rect in enumerate(
                        self._tag_menu_rows(menu) if menu else ()):
                    if _inside(rect, x, y):
                        value_index = self.tag_scroll + offset
                        if value_index < len(self._tag_options()):
                            changed = self.tag_highlight != value_index
                            self.tag_highlight = value_index
                            return True, changed
            if self.sort_open and gallery_bounds is not None:
                menu = self.sort_menu_bounds(bounds, gallery_bounds)
                for index, rect in enumerate(self._sort_rows(menu)
                                              if menu else ()):
                    if _inside(rect, x, y):
                        changed = self.sort_highlight != index
                        self.sort_highlight = index
                        return True, changed
            hover = None
            if _inside(geometry.search, x, y):
                hover = "search"
            else:
                if _inside(geometry.tags, x, y):
                    hover = "tags"
                elif _inside(geometry.sort, x, y):
                    hover = "sort"
            changed = hover != self.hover
            self.hover = hover
            return (bool(self.tag_open or self.sort_open or hover), changed)
        if event.type == "ESC" and event.value == "PRESS":
            if self.tag_open:
                self.tag_open = False
                return True, True
            if self.sort_open:
                self.sort_open = False
                return True, True
            if self.search_focused:
                self.search_focused = False
                return True, True
            return False, False

        if self.tag_open and event.value == "PRESS":
            if event.type in {"UP_ARROW", "DOWN_ARROW"}:
                options = self._tag_options()
                step = -1 if event.type == "UP_ARROW" else 1
                self.tag_highlight = (
                    self.tag_highlight + step) % len(options)
                self._keep_tag_highlight_visible(
                    self._tag_visible_rows(gallery_bounds))
                return True, True
            if event.type in {"RET", "NUMPAD_ENTER"}:
                self._choose_tag(self._tag_options()[self.tag_highlight][0])
                self.tag_open = False
                return True, True

        if (self.tag_open and event.type in {"WHEELUPMOUSE", "WHEELDOWNMOUSE"}
                and gallery_bounds is not None):
            menu = self.tag_menu_bounds(bounds, gallery_bounds)
            if menu is not None and _inside(
                    menu, event.mouse_region_x, event.mouse_region_y):
                old_scroll = self.tag_scroll
                direction = -1 if event.type == "WHEELUPMOUSE" else 1
                self.tag_scroll = min(
                    max(0, self.tag_scroll + direction),
                    max(0, len(self._tag_options()) -
                        self._tag_visible_rows(gallery_bounds)))
                return True, old_scroll != self.tag_scroll

        if (self.sort_open and event.value == "PRESS"
                and event.type in {"UP_ARROW", "DOWN_ARROW"}):
            self.sort_highlight = 1 - self.sort_highlight
            return True, True
        if (self.sort_open and event.value == "PRESS"
                and event.type in {"RET", "NUMPAD_ENTER"}):
            self._choose_sort(bool(self.sort_highlight))
            self.sort_open = False
            return True, True

        if (self.search_focused and event.value == "PRESS"
                and event.type not in {
                    "LEFTMOUSE", "MIDDLEMOUSE", "RIGHTMOUSE",
                    "WHEELUPMOUSE", "WHEELDOWNMOUSE",
                    "WHEELINMOUSE", "WHEELOUTMOUSE"}):
            return self._handle_search_key(event)

        if event.type != "LEFTMOUSE" or event.value != "PRESS":
            return False, False
        geometry = self.geometry(bounds)
        if not geometry.show_controls:
            return False, False
        x, y = event.mouse_region_x, event.mouse_region_y
        changed = False
        was_open = self.sort_open
        was_tag_open = self.tag_open
        if was_tag_open:
            menu = self.tag_menu_bounds(bounds, gallery_bounds)
            if menu is not None:
                for index, (option, rect) in enumerate(zip(
                        self._tag_options(), self._tag_menu_rows(menu))):
                    if _inside(rect, x, y):
                        self._choose_tag(option[0])
                        self.tag_open = False
                        return True, True
            self.tag_open = False
            changed = True
        if was_open:
            menu = self.sort_menu_bounds(bounds, gallery_bounds)
            if menu is not None:
                rows = self._sort_rows(menu)
                for index, rect in enumerate(rows):
                    if _inside(rect, x, y):
                        self._choose_sort(bool(index))
                        self.sort_open = False
                        return True, True
            self.sort_open = False
            changed = True
        if _inside(geometry.search, x, y):
            if self._has_data:
                focus_changed = not self.search_focused
                self.search_focused = True
                self.cursor = len(self.query)
                changed = changed or focus_changed
                return True, changed
            return True, changed
        if _inside(geometry.sort, x, y):
            if self._has_data and not was_open:
                self.sort_open = True
                self.tag_open = False
                self.sort_highlight = int(self.sort_descending)
                self.search_focused = False
                return True, True
            return True, changed
        if _inside(geometry.tags, x, y):
            if self._has_data:
                self.search_focused = False
                self.sort_open = False
                self.tag_open = True
                options = self._tag_options()
                selected = next(
                    (index for index, (value, _label) in enumerate(options)
                     if value == self.grid.tag_filter), 0)
                self.tag_highlight = selected
                self.tag_scroll = 0
                visible = self._tag_visible_rows(gallery_bounds)
                self._keep_tag_highlight_visible(visible)
                return True, True
            return True, changed or self.search_focused
        if self.search_focused:
            self.search_focused = False
            changed = True
        return False, changed

    def _handle_search_key(self, event):
        key = event.type
        if key in {"RET", "NUMPAD_ENTER"}:
            self.search_focused = False
            return True, True
        if key == "ESC":
            self.search_focused = False
            return True, True
        if key == "LEFT_ARROW":
            cursor = max(0, self.cursor - 1)
            changed = cursor != self.cursor
            self.cursor = cursor
            return True, changed
        if key == "RIGHT_ARROW":
            cursor = min(len(self.query), self.cursor + 1)
            changed = cursor != self.cursor
            self.cursor = cursor
            return True, changed
        if key == "HOME":
            changed = self.cursor != 0
            self.cursor = 0
            return True, changed
        if key == "END":
            changed = self.cursor != len(self.query)
            self.cursor = len(self.query)
            return True, changed
        if key == "BACK_SPACE":
            if self.cursor:
                self._set_query(
                    self.query[:self.cursor - 1] + self.query[self.cursor:],
                    self.cursor - 1)
                return True, True
            return True, False
        if key == "DEL":
            if self.cursor < len(self.query):
                self._set_query(
                    self.query[:self.cursor] + self.query[self.cursor + 1:],
                    self.cursor)
                return True, True
            return True, False
        char = getattr(event, "unicode", "")
        if (char and char.isprintable()
                and not getattr(event, "ctrl", False)
                and not getattr(event, "alt", False)):
            self._set_query(
                self.query[:self.cursor] + char + self.query[self.cursor:],
                self.cursor + len(char))
        return True, bool(char and char.isprintable()
                          and not getattr(event, "ctrl", False)
                          and not getattr(event, "alt", False))

    def _set_query(self, query, cursor):
        self.query = query
        self.cursor = cursor
        if self._has_data:
            self.grid.set_view(query, self.sort_descending)

    def _choose_sort(self, descending):
        changed = self.sort_descending != descending
        self.sort_descending = descending
        if self._has_data:
            changed = self.grid.set_view(
                self.query, descending) or changed
        return changed

    def sort_menu_bounds(self, toolbar_bounds, gallery_bounds):
        if not self._has_data:
            return None
        geometry = self.geometry(toolbar_bounds)
        if not geometry.show_controls:
            return None
        gx, gy, gw, gh = gallery_bounds
        scale = self.ui_scale
        height = min(64 * scale, max(0.0, gh))
        width = min(
            max(geometry.sort[2], 170 * scale), geometry.header[2])
        x = min(max(
            geometry.sort[0] + geometry.sort[2] - width,
            geometry.header[0]),
                geometry.header[0] + geometry.header[2] - width)
        top = gy + gh
        return x, max(gy, top - height), width, height

    def _tag_options(self):
        if not self._has_data:
            return ((None, "All Tags"),)
        tags = sorted(
            (label for label, _count in self.grid.tag_counts.values()),
            key=str.casefold)
        return ((None, "All Tags"), *((tag, tag) for tag in tags))

    def _tag_visible_rows(self, gallery_bounds):
        if gallery_bounds is None:
            return 1
        available = max(0.0, gallery_bounds[3])
        return max(1, min(
            7, len(self._tag_options()),
            int(available // max(1.0, 30 * self.ui_scale))))

    def _keep_tag_highlight_visible(self, visible):
        if self.tag_highlight < self.tag_scroll:
            self.tag_scroll = self.tag_highlight
        elif self.tag_highlight >= self.tag_scroll + visible:
            self.tag_scroll = self.tag_highlight - visible + 1

    def tag_menu_bounds(self, toolbar_bounds, gallery_bounds):
        if not self._has_data or gallery_bounds is None:
            return None
        geometry = self.geometry(toolbar_bounds)
        if not geometry.show_controls:
            return None
        rows = self._tag_visible_rows(gallery_bounds)
        height = rows * 30 * self.ui_scale
        width = min(
            max(geometry.tags[2], 170 * self.ui_scale),
            geometry.header[2])
        x = min(max(
            geometry.tags[0] + geometry.tags[2] - width,
            geometry.header[0]),
                geometry.header[0] + geometry.header[2] - width)
        y = gallery_bounds[1] + max(0.0, gallery_bounds[3] - height)
        self.tag_scroll = min(
            self.tag_scroll, max(0, len(self._tag_options()) - rows))
        return x, y, width, height

    def _tag_menu_rows(self, bounds):
        x, y, width, height = bounds
        count = self._tag_visible_rows(
            (0, 0, width, height))
        row_height = height / count
        return tuple(
            (x, y + index * row_height, width, row_height)
            for index in range(count))

    def _choose_tag(self, tag):
        if self._has_data:
            return self.grid.set_tag_filter(tag)
        return False

    def _sort_rows(self, bounds):
        x, y, width, height = bounds
        row = height / 2
        return ((x, y + row, width, row), (x, y, width, row))

    def draw_popup(self, toolbar_bounds, gallery_bounds):
        colors = self.colors
        if self.tag_open:
            bounds = self.tag_menu_bounds(toolbar_bounds, gallery_bounds)
            if bounds is None:
                return
            self.card.draw_details_fill(
                bounds, colors.get("menu_inner", self.fill),
                widget_radius_for(self.card, "menu", bounds[3]))
            self._draw_popup_outline(bounds)
            options = self._tag_options()
            rows = self._tag_menu_rows(bounds)
            for offset, rect in enumerate(rows):
                index = self.tag_scroll + offset
                if index >= len(options):
                    break
                selected = (self.grid.tag_filter is None
                            if options[index][0] is None else
                            options[index][0] == self.grid.tag_filter)
                fill = colors.get("menu_row_inner", self.fill)
                text = colors.get("menu_row_text", self.text)
                self.card.draw_details_fill(
                    rect, fill,
                    widget_radius_for(self.card, "menu_row", rect[3]))
                if selected:
                    fill = colors.get("menu_row_selected", fill)
                    text = colors.get("menu_row_text_selected", text)
                elif index == self.tag_highlight:
                    fill, text, _outline, _outline_selected = self.card.native_hover_colors(
                        fill, text,
                        colors.get("menu_row_outline", text),
                        colors.get("menu_row_outline_selected", text))
                if selected or index == self.tag_highlight:
                    self.card.draw_details_fill(
                        rect, fill,
                        widget_radius_for(self.card, "menu_row", rect[3]))
                self.card.draw_details_text(
                    options[index][1],
                    (rect[0] + 12 * self.ui_scale, rect[1] + rect[3] / 2),
                    12 * self.ui_scale, text,
                    center_y=rect[1] + rect[3] / 2,
                    max_width=max(0.0, rect[2] - 24 * self.ui_scale))
            return
        if not self.sort_open:
            return
        bounds = self.sort_menu_bounds(toolbar_bounds, gallery_bounds)
        if bounds is None:
            return
        self.card.draw_details_fill(
            bounds, colors.get("menu_inner", self.fill),
            widget_radius_for(self.card, "menu", bounds[3]))
        self._draw_popup_outline(bounds)
        for index, rect in enumerate(self._sort_rows(bounds)):
            selected = index == int(self.sort_descending)
            fill = colors.get("menu_row_inner", self.fill)
            text = colors.get("menu_row_text", self.text)
            if selected:
                fill = colors.get("menu_row_selected", fill)
                text = colors.get("menu_row_text_selected", text)
            elif index == self.sort_highlight:
                fill, text, _outline, _outline_selected = self.card.native_hover_colors(
                    fill, text, colors.get("menu_row_outline", text),
                    colors.get("menu_row_outline_selected", text))
            self.card.draw_details_fill(
                rect, fill,
                widget_radius_for(self.card, "menu_row", rect[3]))
            self.card.draw_details_text(
                ("Name (A–Z)", "Name (Z–A)")[index],
                (rect[0] + 12 * self.ui_scale, rect[1] + rect[3] / 2),
                12 * self.ui_scale, text, center_y=rect[1] + rect[3] / 2)
        separator_y = bounds[1] + bounds[3] / 2
        self.card.draw_details_fill(
            (round(bounds[0] + 8 * self.ui_scale),
             round(separator_y - .5),
             max(0.0, round(bounds[0] + bounds[2] - 8 * self.ui_scale)
                 - round(bounds[0] + 8 * self.ui_scale)),
             1.0),
            colors.get("menu_outline", self.text), 0.0)

    def _draw_popup_outline(self, bounds):
        x, y, width, height = bounds
        outline = self.colors.get("menu_outline", self.text)
        self.card.draw_details_lines(
            ((x, y), (x + width, y), (x + width, y + height),
             (x, y + height), (x, y)), outline, max(1.0, self.ui_scale))


def _inside(rect, x, y):
    left, bottom, width, height = rect
    return left <= x < left + width and bottom <= y < bottom + height
