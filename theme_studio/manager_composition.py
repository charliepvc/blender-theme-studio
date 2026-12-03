"""Compose gallery and collapsible details within generic surface bounds."""

from dataclasses import dataclass
import re

from .manager_toolbar import layout_toolbar
from .manager_sidebar import (
    SIDEBAR_COLLAPSED_WIDTH, SIDEBAR_DIVIDER, SIDEBAR_WIDTH,
)
from .manager_grid import GRID_PADDING, layout_grid
from .manager_card import widget_radius_for
from .manager_applied import canonical_source_identity

DETAILS_DIVIDER = 1.0
MANAGER_HEADER_HEIGHT = 44.0
MANAGER_FOOTER_HEIGHT = 34.0
SYNC_BUTTON_WIDTH = 74.0
SYNC_BUTTON_HEIGHT = 28.0
FILE_ACTION_SIZE = 28.0
FILE_ACTION_GAP = 6.0
CONTEXT_MENU_WIDTH = 176.0
CONTEXT_MENU_ROW_HEIGHT = 28.0


@dataclass(frozen=True)
class ManagerGeometry:
    gallery: tuple[float, float, float, float]
    details: tuple[float, float, float, float]
    details_open: bool
    toolbar: tuple[float, float, float, float] | None = None
    sidebar: tuple[float, float, float, float] | None = None
    sidebar_divider: tuple[float, float, float, float] | None = None


def layout_manager(bounds, ui_scale, details_open,
                   details_width=280.0, collapsed_width=28.0,
                   with_toolbar=False, with_sidebar=False,
                   sidebar_collapsed=False):
    x, y, width, height = bounds
    scale = max(0.0, ui_scale)
    sidebar = sidebar_divider = None
    if with_sidebar:
        logical_sidebar_width = (
            SIDEBAR_COLLAPSED_WIDTH if sidebar_collapsed else SIDEBAR_WIDTH)
        sidebar_width = min(logical_sidebar_width * scale, max(0.0, width))
        divider_width = min(
            SIDEBAR_DIVIDER * scale, max(0.0, width - sidebar_width))
        sidebar = (x, y, sidebar_width, height)
        sidebar_divider = (
            x + sidebar_width, y, divider_width, height)
        x += sidebar_width + divider_width
        width = max(0.0, width - sidebar_width - divider_width)
    details_width = min(
        (details_width if details_open else collapsed_width) * scale,
        max(0.0, width))
    divider = min(DETAILS_DIVIDER * scale, max(0.0, width - details_width))
    gallery_width = max(0.0, width - details_width - divider)
    details = (x + gallery_width + divider, y, details_width, height)
    toolbar = None
    gallery_y, gallery_height = y, height
    if with_toolbar:
        header_height = layout_toolbar(
            (x, y, gallery_width, height), scale).header[3]
        toolbar = (x, y + height - header_height, gallery_width, header_height)
        gallery_height = max(0.0, height - header_height)
    return ManagerGeometry(
        (x, gallery_y, gallery_width, gallery_height), details, details_open,
        toolbar, sidebar, sidebar_divider)


class ThemeManagerContent:
    """Coordinate selection, disclosure state, gallery layout and resources."""

    def __init__(
            self, grid, details, ui_scale, toolbar=None, sidebar=None,
            sync_callbacks=None, refresh_callback=None, sync_error=None,
            sync_capability=None, preferred_library=None,
            applied_receipt=None, theme_snapshot=None):
        self.grid = grid
        self.ui_scale = ui_scale
        self.details = details
        self.toolbar = toolbar
        self.sidebar = sidebar
        self.favorites = getattr(grid, "favorites", None)
        self.favorite_error = getattr(grid, "favorite_error", None)
        self.details_open = False
        self.closed = False
        self.apply_request = None
        self.file_action_request = None
        self.theme_action_request = None
        self.context_menu = None
        self.translate = None
        self.sync_callbacks = sync_callbacks or {}
        self.refresh_callback = refresh_callback
        self.sync_error = sync_error
        self.sync_capability = sync_capability
        self.preferred_library = preferred_library
        self.applied_receipt = applied_receipt
        self.theme_snapshot = theme_snapshot
        self._apply_runtime_token = None
        self._draw_context = None
        self._event_context = None
        self.sync_dialog = None
        self._sync_context = None
        self._last_content_rect = None

    def refresh_theme(self, context):
        card = getattr(self.grid, "card", None)
        refresh = getattr(card, "refresh_theme", None)
        if callable(refresh):
            return refresh(context)
        return getattr(card, "theme_colors", {})

    def _geometry(self, content_rect):
        geometry = layout_manager(
            content_rect, self.ui_scale, self.details_open,
            self.details.expanded_width, self.details.collapsed_width,
            self.toolbar is not None, self.sidebar is not None,
            self.sidebar.collapsed if self.sidebar is not None else False)
        scale = max(0.0, self.ui_scale)
        top_padding = GRID_PADDING
        if (scale and geometry.toolbar is not None
                and hasattr(self.grid, "top_padding")):
            controls = layout_toolbar(geometry.toolbar, scale)
            if (controls.show_controls
                    and controls.search[1] == controls.tags[1]):
                gallery_top = geometry.gallery[1] + geometry.gallery[3]
                top_padding = (
                    gallery_top - controls.search[1] + 10 * scale) / scale
        if hasattr(self.grid, "top_padding"):
            self.grid.top_padding = top_padding
        return geometry

    def _header_center(self, geometry):
        if self.toolbar is None or geometry.toolbar is None:
            return None
        controls = self.toolbar.geometry(geometry.toolbar)
        search = controls.search
        return search[1] + search[3] / 2 if search[3] > 0 else None

    def surface_content_rect(self, bounds, ui_scale):
        x, y, width, height = bounds
        scale = max(0.0, ui_scale)
        footer = MANAGER_FOOTER_HEIGHT * scale
        header = MANAGER_HEADER_HEIGHT * scale
        return x, y + footer, width, max(0.0, height - footer - header)

    def draw_surface_background(self, bounds, color):
        card = self.grid.card
        draw_fill = getattr(card, "draw_details_fill", None)
        if callable(draw_fill):
            draw_fill(
                bounds, color,
                widget_radius_for(card, "regular", 20 * self.ui_scale))

    def draw_surface_chrome(self, bounds, ui_scale):
        x, y, width, height = bounds
        scale = max(0.0, ui_scale)
        if width <= 0 or height <= 0 or scale <= 0:
            return
        card = self.grid.card
        colors = getattr(card, "theme_colors", {})
        text = colors.get("regular_text", self.details.panel_text)
        header_bottom = y + height - MANAGER_HEADER_HEIGHT * scale
        draw_fill = getattr(card, "draw_details_fill", None)
        if callable(draw_fill):
            header_color = colors.get("surface", self.details.panel_fill)
            surface_radius = widget_radius_for(
                card, "regular", 20 * scale)
            header_bounds = (
                x, header_bottom, width, MANAGER_HEADER_HEIGHT * scale)
            footer_bounds = (x, y, width, MANAGER_FOOTER_HEIGHT * scale)
            draw_fill(
                header_bounds, header_color,
                min(surface_radius, header_bounds[3] / 2))
            draw_fill(
                (x, header_bottom, width, header_bounds[3] / 2),
                header_color, 0.0)
            draw_fill(
                footer_bounds, header_color,
                min(surface_radius, footer_bounds[3] / 2))
            draw_fill(
                (x, y + footer_bounds[3] / 2,
                 width, footer_bounds[3] / 2), header_color, 0.0)
        card.draw_details_text(
            "Theme Studio Manager", (x + 18 * scale, 0),
            16 * scale, text, "title",
            max_width=max(0.0, width - 60 * scale),
            center_y=(header_bottom + y + height) / 2)

        sync_button = self.sync_button_bounds(bounds, scale)
        if callable(draw_fill):
            draw_fill(sync_button, colors.get(
                "regular_inner", self.details.panel_fill),
                widget_radius_for(card, "regular", sync_button[3]))
        card.draw_details_text(
            "Sync", (sync_button[0] + sync_button[2] / 2, 0),
            12 * scale, text, center_x=sync_button[0] + sync_button[2] / 2,
            center_y=sync_button[1] + sync_button[3] / 2)
        for action in ("IMPORT", "EXPORT"):
            rect = self.file_action_bounds(bounds, scale, action)
            if rect is not None:
                if callable(draw_fill):
                    draw_fill(rect, colors.get(
                        "regular_inner", self.details.panel_fill),
                        widget_radius_for(card, "regular", rect[3]))
                icon = "download" if action == "IMPORT" else "upload"
                icon_size = min(16 * scale, rect[2], rect[3])
                card.draw_details_icon(icon, (
                    rect[0] + (rect[2] - icon_size) / 2,
                    rect[1] + (rect[3] - icon_size) / 2,
                    icon_size, icon_size), text)

        close = self.surface_close_bounds(bounds, scale)
        icon_size = min(16 * scale, close[2], close[3])
        card.draw_details_icon(
            "close", (
                close[0] + (close[2] - icon_size) / 2,
                close[1] + (close[3] - icon_size) / 2,
                icon_size, icon_size), text)

        footer_center = y + MANAGER_FOOTER_HEIGHT * scale / 2
        footer_text = colors.get("regular_text", self.details.panel_text)
        card.draw_details_text(
            "v.06", (x + 18 * scale, 0), 11 * scale,
            footer_text, center_y=footer_center)
        all_records = getattr(self.grid, "all_records", None)
        real_data = all_records is not None
        tag_error = getattr(self.grid, "tag_error", None) if real_data else None
        favorite_error = (
            self.favorite_error if real_data else None)
        error = (
            ("Can't load tags" if getattr(
                self.grid, "tag_error_kind", None) == "load" else
             "Can't save tag") if tag_error else
            ("Can't load favorites" if getattr(
                self.grid, "favorite_error_kind", None) == "load" else
             "Can't save favorite") if favorite_error else None)
        if error:
            size = 11 * scale
            error_width = card.measure_details_text(error, size)[0]
            right = x + width - 18 * scale
            card.draw_details_text(
                error, (right - error_width, 0), size, footer_text,
                max_width=max(0.0, right - x - 18 * scale),
                center_y=footer_center)

    @staticmethod
    def surface_close_bounds(bounds, scale):
        x, y, width, height = bounds
        size = round(min(32 * scale, width, height))
        return (
            round(x + max(0.0, width - 8 * scale - size)),
            round(y + max(0.0, height - 8 * scale - size)),
            size, size)

    @staticmethod
    def sync_button_bounds(bounds, scale):
        close = ThemeManagerContent.surface_close_bounds(bounds, scale)
        width = min(SYNC_BUTTON_WIDTH * scale, max(0.0, close[0] - bounds[0]))
        height = min(SYNC_BUTTON_HEIGHT * scale, close[3])
        return (
            close[0] - 8 * scale - width,
            close[1] + (close[3] - height) / 2,
            width, height)

    def file_action_bounds(self, bounds, scale, action):
        if action == "EXPORT" and getattr(
                self.grid, "selected_record", None) is None:
            return None
        sync = self.sync_button_bounds(bounds, scale)
        offset = (FILE_ACTION_SIZE + FILE_ACTION_GAP) * scale
        index = 2 if action == "EXPORT" else 1
        size = round(FILE_ACTION_SIZE * scale)
        return (
            round(sync[0] - index * offset),
            round(sync[1] + (sync[3] - size) / 2),
            size, size)

    def surface_pointer_action(self, x, y, bounds, ui_scale):
        scale = max(0.0, ui_scale)
        close = self.surface_close_bounds(bounds, scale)
        if _rect_hit(close, x, y):
            return "CLOSE"
        if _rect_hit(self.sync_button_bounds(bounds, scale), x, y):
            return "SYNC"
        for action in ("EXPORT", "IMPORT"):
            rect = self.file_action_bounds(bounds, scale, action)
            if rect is not None and _rect_hit(rect, x, y):
                return action
        left, bottom, width, height = bounds
        header_bottom = bottom + height - MANAGER_HEADER_HEIGHT * scale
        top = bottom + height
        edge = 8 * scale
        if (left + edge <= x < left + width - edge
                and header_bottom <= y < top):
            return "MOVE"
        return None

    def prepare_resize(self, content_rect):
        if not self.closed:
            self._last_content_rect = content_rect
            geometry = self._geometry(content_rect)
            header_center = self._header_center(geometry)
            if self.sidebar is not None:
                self.sidebar.prepare_resize(
                    geometry.sidebar, header_center)
            self.grid.prepare_resize(geometry.gallery)
            self.details.prepare_resize(
                geometry.details, self.ui_scale, self.details_open,
                header_center)

    def draw(self, content_rect):
        if self.closed:
            return
        self._last_content_rect = content_rect
        self._draw_context = self._event_context
        geometry = self._geometry(content_rect)
        header_center = self._header_center(geometry)
        if getattr(self.grid, "records", None) is not None:
            self.details.set_record(self.grid.selected_record)
            self._refresh_applied_state()
        if self.sidebar is not None and getattr(
                self.grid, "all_records", None) is not None:
            self.sidebar.active_filter = (
                "Favorites" if self.grid.favorites_only else "All Themes")
            self.sidebar.tag_counts = self.grid.tag_counts
            self.sidebar.active_tag = self.grid.tag_filter
        if self.sidebar is not None:
            if getattr(self.grid, "all_records", None) is not None:
                self.sidebar.theme_count = self.grid.total_count
                self.sidebar.favorite_count = sum(
                    self.grid._is_favorite(record)
                    for record in self.grid.all_records)
                self.sidebar.tag_counts = self.grid.tag_counts
            self.sidebar.draw(
                geometry.sidebar, geometry.sidebar_divider, header_center)
        if self.toolbar is not None:
            self.toolbar.draw(geometry.toolbar)
        self.grid.draw(geometry.gallery)
        self.details.draw(
            geometry.details, self.ui_scale, self.details_open,
            header_center)
        self._draw_context_menu()
        if self.toolbar is not None:
            self.toolbar.draw_popup(geometry.toolbar, geometry.gallery)
        if self.sync_dialog is not None:
            self._draw_sync_dialog(content_rect)

    def handle_event(self, event, content_rect):
        if self.closed:
            return False, False
        self._last_content_rect = content_rect
        if self.sync_dialog is not None:
            return self._handle_sync_dialog_event(event, content_rect)
        geometry = self._geometry(content_rect)
        if self.context_menu is not None:
            handled, changed = self._handle_context_menu_event(
                event, geometry.gallery)
            if handled:
                return handled, changed
        header_center = self._header_center(geometry)
        toolbar_changed = False
        if getattr(self.details, "tag_editing", False):
            handled, changed = self.details.handle_tag_edit_event(
                event, geometry.details, self.ui_scale, self.details_open,
                self.grid, header_center)
            if handled:
                self.details.set_record(self.grid.selected_record)
                if changed:
                    self.prepare_resize(content_rect)
                return True, changed
        if self.toolbar is not None:
            previous_tag_filter = getattr(self.grid, "tag_filter", None)
            handled, changed = self.toolbar.handle_event(
                event, geometry.toolbar, geometry.gallery)
            toolbar_changed = changed
            if getattr(self.grid, "tag_filter", None) != previous_tag_filter:
                self.details.set_record(self.grid.selected_record)
                if self.sidebar is not None:
                    self.sidebar.active_tag = self.grid.tag_filter
            if handled:
                if changed:
                    self.prepare_resize(content_rect)
                return True, changed
            if changed:
                self.prepare_resize(content_rect)
        if self.sidebar is not None:
            was_collapsed = self.sidebar.collapsed
            previous_filter = self.sidebar.active_filter
            handled, changed = self.sidebar.handle_event(
                event, geometry.sidebar, header_center)
            if (handled and event.type == "LEFTMOUSE"
                    and event.value == "PRESS"
                    and getattr(self.grid, "all_records", None) is not None
                    and self.sidebar.active_filter != previous_filter
                    and self.sidebar.active_filter in {"All Themes", "Favorites"}):
                favorites_only = self.sidebar.active_filter == "Favorites"
                filter_changed = self.grid.set_favorites_only(favorites_only)
                if filter_changed:
                    self.favorite_error = self.grid.favorite_error
                    self.details.set_record(self.grid.selected_record)
                    self.prepare_resize(content_rect)
                return True, changed or filter_changed or toolbar_changed
            if (handled and event.type == "LEFTMOUSE"
                    and event.value == "PRESS"
                    and getattr(self.grid, "all_records", None) is not None
                    and self.sidebar.active_tag != self.grid.tag_filter):
                self.grid.set_tag_filter(self.sidebar.active_tag)
                self.details.set_record(self.grid.selected_record)
                self.prepare_resize(content_rect)
                return True, True
            if handled:
                if changed:
                    try:
                        self.prepare_resize(content_rect)
                    except Exception:
                        self.sidebar.collapsed = was_collapsed
                        raise
                return True, changed or toolbar_changed
        tag_control_hit = getattr(self.details, "tag_control_hit", None)
        tag_action = (tag_control_hit(
            event, geometry.details, self.ui_scale, self.details_open,
            header_center) if tag_control_hit is not None else None)
        if tag_action is not None:
            action, tag = tag_action
            if action == "add":
                self.details.start_tag_edit()
                self.prepare_resize(content_rect)
                return True, True
            previous_error = self.grid.tag_error
            removed = self.grid.remove_tag(
                self.details.record, tag)
            self.details.tag_error = self.grid.tag_error
            self.details.tag_error_kind = self.grid.tag_error_kind
            self.details.set_record(self.grid.selected_record)
            if removed:
                self.prepare_resize(content_rect)
            return True, removed or self.grid.tag_error != previous_error
        action_hit = getattr(self.details, "action_hit", None)
        theme_action = (action_hit(
            event, geometry.details, self.ui_scale, self.details_open,
            header_center) if action_hit is not None else None)
        if theme_action:
            record = self.grid.selected_record
            signature = record.get("signature", "") if record else ""
            digest = (
                signature.partition(":")[0]
                if isinstance(signature, str) else "")
            if not re.fullmatch(r"[0-9a-fA-F]{64}", digest):
                digest = ""
            self.theme_action_request = {
                "action": theme_action,
                "record": record,
                "source_digest": digest,
            }
            return True, True
        handled, changed = self.details.handle_event(
            event, geometry.details, self.ui_scale, self.details_open,
            header_center)
        if self.details.favorite_hit(
                event, geometry.details, self.ui_scale, self.details_open,
                header_center):
            record = self.details.record
            previous_error = self.grid.favorite_error
            saved = self.grid.toggle_favorite(record)
            self.favorite_error = self.grid.favorite_error
            self.details.set_record(self.grid.selected_record)
            if saved:
                self.prepare_resize(content_rect)
            return True, saved or (
                self.favorite_error != previous_error)
        if self.details.apply_hit(
                event, geometry.details, self.ui_scale, self.details_open,
                header_center):
            if self.grid.selected_record is not None:
                self.apply_request = self.grid.selected_record
            return True, self.apply_request is not None
        if handled:
            if (changed and event.type == "LEFTMOUSE"
                    and event.value == "PRESS"):
                self._set_details_open(not self.details_open, content_rect)
                return True, True
            return True, changed or toolbar_changed

        handled, changed = self.grid.handle_event(event, geometry.gallery)
        self.favorite_error = self.grid.favorite_error
        if handled and event.type == "LEFTMOUSE" and event.value == "PRESS":
            self.details.set_record(self.grid.selected_record)
            if getattr(self.grid, "last_action", None) == "favorite":
                if getattr(self.grid, "last_favorite_saved", False):
                    self.prepare_resize(content_rect)
                return True, changed or toolbar_changed
            if getattr(self.grid, "last_action", None) == "deselect":
                self._set_details_open(False, content_rect)
                return True, changed or toolbar_changed
            if getattr(self.grid, "last_action", None) is None:
                return True, changed or toolbar_changed
            self._set_details_open(True, content_rect)
            return True, True
        if handled and getattr(self.grid, "last_action", None) == "context_menu":
            selected_index = self.grid.selected_index
            old_grid = layout_grid(
                geometry.gallery, self.ui_scale, self.grid.item_count,
                self.grid.card_size, self.grid.scroll_offset,
                getattr(self.grid, "top_padding", None))
            old_cell = old_grid.cells[
                old_grid.visible_indices.index(selected_index)]
            selected_center = old_cell[1] + old_cell[3] / 2
            self.context_menu = {
                "record": self.grid.selected_record,
                "bounds": (event.mouse_region_x, event.mouse_region_y),
            }
            self.details.set_record(self.grid.selected_record)
            self._set_details_open(True, content_rect)
            self._preserve_grid_item_y(
                selected_index, selected_center, content_rect)
            return True, True
        return handled or toolbar_changed, changed or toolbar_changed

    def begin_apply_request(self, filepath, digest, runtime_token):
        if self.applied_receipt is not None:
            self.applied_receipt.cancel_all()
            self._apply_runtime_token = None
        if self.applied_receipt is None:
            return None
        if (runtime_token is None or getattr(runtime_token, "closed", True)
                or self.closed):
            return None
        selected = self.grid.selected_record
        signature = selected.get("signature", "") if selected else ""
        selected_digest = (
            signature.partition(":")[0]
            if isinstance(signature, str) else "")
        if (selected is None
                or selected.get("filepath") != filepath
                or selected_digest != digest):
            return None
        nonce = self.applied_receipt.request(
            filepath, digest, runtime_token)
        self._apply_runtime_token = runtime_token if nonce else None
        return nonce

    def cancel_apply_request(self, nonce):
        if self.applied_receipt is not None:
            self.applied_receipt.cancel(nonce)
            if (self.applied_receipt.pending is None
                    or self.applied_receipt.pending[0] == nonce):
                self._apply_runtime_token = None
        return True

    def cancel_all_apply_requests(self):
        if self.applied_receipt is not None:
            self.applied_receipt.cancel_all()
        self._apply_runtime_token = None

    def acknowledge_applied(
            self, nonce, filepath, digest, runtime_token,
            current_identity, snapshot):
        if (self.closed or runtime_token is None
                or getattr(runtime_token, "closed", True)
                or getattr(runtime_token, "content", None) is not self
                or current_identity is None
                or current_identity[1] != digest
                or self.applied_receipt is None
                or self.applied_receipt.pending_identity != current_identity):
            return False
        if self.applied_receipt is None or self.applied_receipt.pending is None:
            return False
        pending = self.applied_receipt.pending
        if (pending[0] != nonce or pending[1] != current_identity
                or pending[2] is not runtime_token
                or self._apply_runtime_token is not runtime_token):
            return False
        result = self.applied_receipt.acknowledge(
            nonce, filepath, digest, runtime_token, snapshot)
        if result:
            self._apply_runtime_token = None
        return result

    def _refresh_applied_state(self):
        record = self.grid.selected_record
        applied = False
        if record is not None and self.applied_receipt is not None:
            signature = record.get("signature", "")
            digest = (
                signature.partition(":")[0]
                if isinstance(signature, str) else "")
            if not re.fullmatch(r"[0-9a-fA-F]{64}", digest):
                digest = ""
            if (self.applied_receipt.has_candidate(
                    record.get("filepath"), digest)
                    and self.theme_snapshot is not None
                    and self._draw_context is not None):
                try:
                    snapshot = self.theme_snapshot(self._draw_context)
                except Exception:
                    snapshot = None
                if snapshot is None:
                    self.applied_receipt.invalidate_snapshot(
                        record.get("filepath"), digest)
                applied = self.applied_receipt.applied(
                    record.get("filepath"), digest, snapshot)
        self.details.applied = applied

    def set_draw_context(self, context):
        self._draw_context = context
        self._event_context = context

    def _context_menu_geometry(self, bounds):
        if self.context_menu is None:
            return ()
        x, y = self.context_menu["bounds"]
        gx, gy, gw, gh = bounds
        scale = max(0.0, self.ui_scale)
        width = min(CONTEXT_MENU_WIDTH * scale, gw)
        inset = min(5.0 * scale, gh / 12)
        available = max(0.0, gh - 2 * inset)
        row = min(CONTEXT_MENU_ROW_HEIGHT * scale, available / 5.6)
        gap = min(2.0 * scale, row * .1)
        separator_gap = min(8.0 * scale, row * .3)
        height = row * 5 + gap * 3 + separator_gap + 2 * inset
        x = min(max(gx, x), gx + gw - width)
        y = min(max(gy, y - height), gy + gh - height)
        panel = (x, y, width, height)
        cursor = y + height - inset
        rows = []
        for index in range(5):
            cursor -= row
            rows.append((x, cursor, width, row))
            if index < 4:
                cursor -= separator_gap if index == 3 else gap
        rows = tuple(rows)
        return panel, rows

    @staticmethod
    def _context_delete_enabled(record):
        return bool(
            record.get("is_user")
            or (record.get("source") != "Built-in"
                and record.get("pair_id")
                and len(record.get("aliases", ())) == 2))

    def dismiss_context_menu(self):
        if self.context_menu is None:
            return False
        self.context_menu = None
        return True

    def context_menu_contains(self, x, y, content_rect):
        if self.context_menu is None:
            return False
        panel, _rows = self._context_menu_geometry(
            self._geometry(content_rect).gallery)
        return _rect_hit(panel, x, y)

    def _preserve_grid_item_y(self, index, center_y, content_rect):
        geometry = self._geometry(content_rect)
        target = layout_grid(
            geometry.gallery, self.ui_scale, self.grid.item_count,
            self.grid.card_size,
            top_padding=getattr(self.grid, "top_padding", None))
        if target.columns <= 0:
            return
        card_height = target.card_size[1]
        row = index // target.columns
        top = target.viewport[1] + target.viewport[3]
        base_center = (
            top - card_height - row * (card_height + target.gap)
            + card_height / 2)
        self.grid.scroll_offset = min(
            max(0.0, center_y - base_center), target.max_scroll)
        self.grid.prepare_resize(geometry.gallery)

    def _draw_context_menu(self):
        if self.context_menu is None or self._last_content_rect is None:
            return
        geometry = self._geometry(self._last_content_rect)
        panel, rows = self._context_menu_geometry(geometry.gallery)
        card = self.grid.card
        scale = max(0.0, self.ui_scale)
        colors = getattr(card, "theme_colors", {})
        card.draw_details_fill(
            panel, colors.get("menu_inner", self.details.panel_fill),
            widget_radius_for(card, "menu", panel[3]))
        self._draw_menu_outline(panel, colors, scale)
        labels = ("Apply", "Edit Theme", "Export", "Duplicate", "Delete")
        if callable(self.translate):
            labels = tuple(self.translate(label) for label in labels)
        font_size = min(12 * scale, rows[0][3] * .55)
        # Use one font reference so descenders do not shift individual baselines.
        baseline_offset = card.measure_details_text("Hg", font_size)[1] / 2
        for index, (row, label) in enumerate(zip(rows, labels)):
            color = colors.get("menu_row_text", self.details.panel_text)
            enabled = index != 4 or self._context_delete_enabled(
                self.context_menu["record"])
            if index == self.context_menu.get("hover") and enabled:
                hover, color, _outline, _outline_selected = card.native_hover_colors(
                    colors.get("menu_row_inner", self.details.panel_fill),
                    color,
                    colors.get("menu_row_outline", self.details.panel_text),
                    colors.get(
                        "menu_row_outline_selected",
                        self.details.panel_text))
                card.draw_details_fill(
                    (row[0] + 3 * scale, row[1] + 2 * scale,
                     max(0.0, row[2] - 6 * scale),
                     max(0.0, row[3] - 4 * scale)),
                    hover, widget_radius_for(
                        card,
                        "menu_row", max(0.0, row[3] - 4 * scale)))
            if not enabled:
                color = (*color[:3],
                         (color[3] if len(color) > 3 else 1.0) * .5)
            card.draw_details_text(
                label, (row[0] + 14 * scale,
                        row[1] + row[3] / 2 - baseline_offset),
                font_size, color,
                max_width=max(0.0, row[2] - 24 * scale))
            if index == 4:
                divider_y = (
                    rows[3][1] + rows[4][1] + rows[4][3]) / 2
                divider_color = colors.get(
                    "menu_outline", self.details.panel_text)
                divider_rect = (
                    round(row[0] + 8 * scale),
                    round(divider_y - .5),
                    max(0.0, round(row[0] + row[2] - 8 * scale)
                        - round(row[0] + 8 * scale)),
                    1.0)
                card.draw_details_fill(divider_rect, divider_color, 0.0)

    def _draw_menu_outline(self, panel, colors, scale):
        x, y, width, height = panel
        color = colors.get("menu_outline", self.details.panel_text)
        self.grid.card.draw_details_lines(
            ((x, y), (x + width, y), (x + width, y + height),
             (x, y + height), (x, y)), color, max(1.0, scale))

    def _handle_context_menu_event(self, event, gallery):
        if event.type == "ESC" and event.value == "PRESS":
            self.context_menu = None
            return True, True
        panel, rows = self._context_menu_geometry(gallery)
        record = self.context_menu["record"]
        if event.type == "MOUSEMOVE":
            x, y = event.mouse_region_x, event.mouse_region_y
            hover = next(
                (index for index, row in enumerate(rows)
                 if _rect_hit(row, x, y)), None)
            if hover == 4 and not self._context_delete_enabled(record):
                hover = None
            changed = hover != self.context_menu.get("hover")
            self.context_menu["hover"] = hover
            return True, changed
        if event.type in {"WHEELUPMOUSE", "WHEELDOWNMOUSE"}:
            self.context_menu = None
            return False, True
        if event.type not in {"LEFTMOUSE", "RIGHTMOUSE"} or event.value != "PRESS":
            return True, False
        x, y = event.mouse_region_x, event.mouse_region_y
        if not _rect_hit(panel, x, y):
            self.context_menu = None
            return True, True
        if event.type == "RIGHTMOUSE":
            return True, False
        action = next(
            (index for index, row in enumerate(rows)
             if _rect_hit(row, x, y)), None)
        if action is None or (
                action == 4 and not self._context_delete_enabled(record)):
            return True, False
        self.context_menu = None
        if action == 0:
            self.apply_request = record
        elif action == 2:
            self.file_action_request = {"action": "export", "record": record}
        else:
            self.theme_action_request = {
                "action": ("edit" if action == 1 else
                           "duplicate" if action == 3 else "delete"),
                "record": record,
                "source_digest": record.get("signature", "").partition(":")[0],
            }
        return True, True

    def refresh_after_import(self, context, filepath):
        if self.refresh_callback is None:
            raise RuntimeError("Theme gallery refresh is unavailable.")
        records = self.refresh_callback(context, filepath)
        self.set_event_context(context)
        self._invalidate_receipts(records)
        self.grid.replace_records(records, filepath)
        self.details.set_record(self.grid.selected_record)
        self.prepare_resize(self._geometry_from_current())

    def refresh_after_delete(self, context):
        if self.refresh_callback is None:
            raise RuntimeError("Theme gallery refresh is unavailable.")
        records = self.refresh_callback(context, None)
        self.set_event_context(context)
        self._invalidate_receipts(records)
        self.grid.replace_records(records, None)
        self.grid.selected_index = None
        self.details.set_record(None)
        self.prepare_resize(self._geometry_from_current())

    def _invalidate_receipts(self, records):
        if self.applied_receipt is None:
            return
        self.cancel_all_apply_requests()
        signatures = {}
        for record in records:
            signature = record.get("signature", "")
            digest = (
                signature.partition(":")[0]
                if isinstance(signature, str) else "")
            for path in {record.get("filepath"), *record.get("aliases", ())}:
                if not isinstance(path, str) or not path:
                    continue
                signatures[path] = digest
        identities = set()
        for filepath, digest in signatures.items():
            identity = canonical_source_identity(filepath, digest)
            if identity is not None:
                identities.add(identity)
                self.applied_receipt.cache_identity(filepath, identity)
            self.applied_receipt.invalidate_changed(filepath, digest)
        self.applied_receipt.invalidate_missing(identities)

    def refresh_records(self, records):
        self._invalidate_receipts(records)
        selected = self.grid.selected_record
        preferred = selected.get("filepath") if selected else None
        self.grid.replace_records(records, preferred)
        self.details.set_record(self.grid.selected_record)

    @property
    def sync_dialog_open(self):
        return self.sync_dialog is not None

    def set_event_context(self, context):
        self._sync_context = context
        self._event_context = context

    def handle_surface_action(self, action, context, content_rect):
        if action == "IMPORT":
            self.file_action_request = "import"
            return True, True
        if action == "EXPORT":
            record = self.grid.selected_record
            if record is not None:
                self.file_action_request = {
                    "action": "export",
                    "record": record,
                }
            return self.file_action_request is not None, True
        if action != "SYNC" or self.sync_dialog is not None:
            return False, False
        self._sync_context = context
        self._last_content_rect = content_rect
        self._open_sync_dialog(content_rect)
        return True, True

    def _sync_callback(self, name):
        if isinstance(self.sync_callbacks, dict):
            callback = self.sync_callbacks.get(name)
        else:
            callback = getattr(self.sync_callbacks, name, None)
        return callback if callable(callback) else None

    def _sync_ready(self):
        if not callable(self.sync_capability):
            return False
        try:
            return self.sync_capability(self._sync_context) is True
        except Exception:
            return False

    @staticmethod
    def _sync_update_message():
        return "Update Theme Studio before synchronizing themes."

    @staticmethod
    def _sync_plan_error(error):
        prefix = "Selected asset library is unavailable: "
        if isinstance(error, BaseException) and str(error).startswith(prefix):
            return (
                "Selected library folder is unavailable. Choose another "
                "library or update Blender's asset library location.")
        return "Could not prepare Sync. Review the library and try again."

    def _open_sync_dialog(self, bounds):
        if not self._sync_ready():
            self.sync_dialog = {
                "stage": "message",
                "message": self._sync_update_message(),
            }
            return
        if self.sync_error:
            self.sync_dialog = {
                "stage": "message",
                "message": "Could not verify existing theme pairs. Reopen manager.",
            }
            return
        configured = self._sync_callback("configured_libraries")
        if configured is None:
            self.sync_dialog = {
                "stage": "message",
                "message": "Sync is unavailable in this manager.",
            }
            return
        try:
            libraries = tuple(
                (str(name), str(path))
                for name, path in configured(self._sync_context))
        except Exception:
            self.sync_dialog = {
                "stage": "message",
                "message": "Could not read configured theme libraries.",
            }
            return
        if not libraries:
            self.sync_dialog = {
                "stage": "message",
                "message": (
                    "No theme library is configured. Add a library in "
                    "Preferences, then try Sync again."),
            }
            return
        preferred = None
        if callable(self.preferred_library):
            try:
                preferred = self.preferred_library(self._sync_context)
            except Exception:
                preferred = None
        library_index = next(
            (index for index, (_name, path) in enumerate(libraries)
             if preferred and path == preferred), None)
        required = (
            "plan_library_sync", "execute_library_sync",
            "confirmed_theme_pairs")
        if any(self._sync_callback(name) is None for name in required):
            self.sync_dialog = {
                "stage": "message",
                "message": "Sync is unavailable in this manager.",
            }
            return
        self.sync_dialog = {
            "stage": "confirm",
            "libraries": libraries,
            "library_index": library_index,
            "library_menu": False,
            "library_scroll": 0,
            "plan": None,
            "conflicts": (),
            "choices": {},
            "conflict_scroll": 0,
            "message": "",
        }

    def _sync_dialog_geometry(self, bounds):
        x, y, width, height = bounds
        dialog = self.sync_dialog
        if dialog is None:
            return {}
        scale = max(0.0, self.ui_scale)
        stage = dialog["stage"]
        libraries = dialog.get("libraries", ())
        library_rows = 0
        if stage == "confirm" and dialog.get("library_menu") and scale > 0:
            available_height = max(0.0, height - 20.0 * scale)
            max_rows = max(
                1, int((available_height - 222.0 * scale)
                       // (28.0 * scale)))
            library_rows = min(6, len(libraries), max_rows)
        menu_height = library_rows * 28.0 * scale
        if stage == "conflicts":
            desired_height = 460.0 * scale
        elif stage == "confirm":
            menu_extra = (
                12.0 + library_rows * 28.0
                if dialog.get("library_menu") else 0.0)
            desired_height = (210.0 + menu_extra) * scale
        else:
            desired_height = 190.0 * scale
        desired_width = 600.0 if stage == "conflicts" else 500.0
        panel_width = min(
            desired_width * scale, max(0.0, width - 24.0 * scale))
        panel_height = min(desired_height, max(0.0, height - 20.0 * scale))
        panel = (
            x + (width - panel_width) / 2,
            y + (height - panel_height) / 2,
            panel_width, panel_height)
        left, bottom, panel_width, panel_height = panel
        button_y = bottom + 14.0 * scale
        cancel = (
            left + panel_width - 224.0 * scale, button_y,
            96.0 * scale, 32.0 * scale)
        confirm = (
            left + panel_width - 116.0 * scale, button_y,
            102.0 * scale, 32.0 * scale)
        message = (
            left + 22.0 * scale,
            bottom + panel_height - 74.0 * scale)
        message_secondary = (
            message[0], message[1] - 18.0 * scale)
        selector = (
            left + 22.0 * scale, bottom + 68.0 * scale,
            max(0.0, panel_width - 44.0 * scale), 34.0 * scale)
        list_viewport = (
            left + 16.0 * scale, bottom + 58.0 * scale,
            max(0.0, panel_width - 32.0 * scale),
            max(0.0, panel_height - 142.0 * scale))
        row_height = max(1.0, 70.0 * scale)
        visible_rows = max(1, int(list_viewport[3] // row_height))
        rows = []
        for offset in range(visible_rows):
            index = dialog.get("conflict_scroll", 0) + offset
            if index >= len(dialog.get("conflicts", ())):
                break
            row_y = list_viewport[1] + list_viewport[3] - (offset + 1) * row_height
            row = (list_viewport[0], row_y, list_viewport[2], row_height)
            gap = 8.0
            option_width = max(0.0, (row[2] - gap) / 2)
            rows.append((
                index, row,
                (row[0], row[1] + 5.0, option_width, 28.0),
                (row[0] + option_width + gap, row[1] + 5.0,
                 option_width, 28.0)))
        library_menu = (
            selector[0], selector[1] + selector[3] + 8.0 * scale,
            selector[2], menu_height)
        menu_rows = tuple(
            (library_menu[0], library_menu[1] + index * 28.0 * scale,
             library_menu[2], 28.0 * scale)
            for index in range(library_rows))
        return {
            "panel": panel, "cancel": cancel, "confirm": confirm,
            "message": message, "message_secondary": message_secondary,
            "title": (
                panel[0] + 22.0 * scale,
                panel[1] + panel[3] - 42.0 * scale),
            "selector": selector,
            "list_viewport": list_viewport, "rows": tuple(rows),
            "library_menu": library_menu, "menu_rows": menu_rows,
            "visible_rows": visible_rows,
        }

    def _draw_sync_dialog(self, bounds):
        dialog = self.sync_dialog
        if dialog is None:
            return
        card = self.grid.card
        scale = max(0.0, self.ui_scale)
        geometry = self._sync_dialog_geometry(bounds)
        panel = geometry["panel"]
        colors = getattr(card, "theme_colors", {})
        fill = colors.get("menu_inner", self.details.panel_fill)
        text = colors.get("menu_text", self.details.panel_text)
        control_fill = colors.get(
            "field_inner", self.details.panel_fill)
        card.draw_details_fill(
            panel, fill, widget_radius_for(card, "menu", panel[3]))
        self._draw_menu_outline(panel, colors, scale)
        title = {
            "confirm": "Sync themes",
            "conflicts": "Choose which versions to keep",
            "message": "Sync themes",
            "result": "Sync result",
        }.get(dialog["stage"], "Sync themes")
        card.draw_details_text(
            title, geometry["title"],
            16 * scale, text, "title", max_width=panel[2] - 44 * scale)
        if dialog["stage"] == "confirm":
            card.draw_details_text(
                "Make the same themes available in your library and Blender?",
                geometry["message"], 12 * scale, text,
                max_width=panel[2] - 44 * scale)
            card.draw_details_text(
                "Blender's personal presets for this version will be updated.",
                geometry["message_secondary"],
                11 * scale, text, max_width=panel[2] - 44 * scale)
            libraries = dialog["libraries"]
            selector = geometry["selector"]
            selector_fill = (
                colors.get("field_selected", control_fill)
                if dialog["library_menu"] else control_fill)
            selector_text = (
                colors.get("field_text_selected", text)
                if dialog["library_menu"] else
                colors.get("field_text", text))
            card.draw_details_fill(
                selector, selector_fill,
                widget_radius_for(card, "field", selector[3]))
            index = dialog["library_index"]
            label = (
                f"Library: {libraries[index][0]}"
                if index is not None else "Choose a library")
            card.draw_details_icon(
                "chevron-down",
                (selector[0] + selector[2] - 26 * scale,
                 selector[1] + (selector[3] - 12 * scale) / 2,
                 12 * scale, 12 * scale), text)
            if dialog["library_menu"]:
                menu = geometry["library_menu"]
                visible = geometry["menu_rows"]
                menu_fill = fill
                card.draw_details_fill(
                    menu, menu_fill, widget_radius_for(card, "menu", menu[3]))
                self._draw_menu_outline(menu, colors, scale)
                start = dialog["library_scroll"]
                for offset, row in enumerate(visible):
                    item_index = start + offset
                    if item_index >= len(libraries):
                        break
                    selected = item_index == index
                    hovered = dialog.get("hover") == ("library", item_index)
                    row_fill = colors.get("menu_row_inner", fill)
                    row_text = colors.get("menu_row_text", text)
                    if selected:
                        row_fill = colors.get("menu_row_selected", fill)
                        row_text = colors.get(
                            "menu_row_text_selected", text)
                    elif hovered:
                        row_fill, row_text, _outline, _outline_selected = (
                            card.native_hover_colors(
                            row_fill, row_text,
                            colors.get("menu_row_outline", text),
                            colors.get("menu_row_outline_selected", text)))
                    card.draw_details_fill(
                        row, row_fill,
                        widget_radius_for(card, "menu_row", row[3]))
                    if selected:
                        card.draw_details_icon(
                            "check",
                            (row[0] + 8 * scale,
                             row[1] + (row[3] - 12 * scale) / 2,
                              12 * scale, 12 * scale),
                            row_text)
                    card.draw_details_text(
                        libraries[item_index][0],
                        (row[0] + (28 if selected else 10) * scale,
                         row[1] + row[3] / 2),
                        12 * scale,
                        row_text,
                        max_width=max(
                            0.0, row[2] -
                            (38 if selected else 20) * scale),
                        center_y=row[1] + row[3] / 2)
            card.draw_details_text(
                label, (selector[0] + 12 * scale,
                        selector[1] + selector[3] / 2),
                12 * scale, selector_text,
                max_width=selector[2] - 40 * scale,
                center_y=selector[1] + selector[3] / 2)
        elif dialog["stage"] == "conflicts":
            card.draw_details_text(
                "Choose a version for each conflict. No files change until Sync.",
                geometry["message"], 11 * scale, text,
                max_width=panel[2] - 44 * scale)
            viewport = geometry["list_viewport"]
            for index, row, library_button, preset_button in geometry["rows"]:
                conflict = dialog["conflicts"][index]
                card.draw_details_text(
                    str(conflict.get("name", "Theme")),
                    (row[0] + 6 * scale, row[1] + row[3] - 20 * scale),
                    12 * scale, text,
                    max_width=max(0.0, row[2] - 12 * scale))
                self._draw_sync_choice(
                    library_button, "Library",
                    dialog["choices"].get(conflict["pair_id"]) == "library",
                    scale,
                    dialog.get("hover") ==
                    ("choice", conflict["pair_id"], "library"))
                self._draw_sync_choice(
                    preset_button, "Blender",
                    dialog["choices"].get(conflict["pair_id"]) == "preset",
                    scale,
                    dialog.get("hover") ==
                    ("choice", conflict["pair_id"], "preset"))
            if len(dialog["conflicts"]) > geometry["visible_rows"]:
                card.draw_details_text(
                    "Scroll for more conflicts",
                    (viewport[0] + viewport[2] - 132 * scale,
                     viewport[1] + 4 * scale),
                    10 * scale, text, max_width=128 * scale)
        elif dialog["stage"] in {"message", "result"}:
            card.draw_details_text(
                dialog["message"], geometry["message"],
                12 * scale, text, max_width=panel[2] - 44 * scale)
        self._draw_sync_button(
            geometry["cancel"],
            "Close" if dialog["stage"] in {"message", "result"} else "Cancel",
            scale, hover=dialog.get("hover") == ("button", "cancel"))
        if dialog["stage"] in {"confirm", "conflicts"}:
            enabled = (
                (dialog["stage"] == "confirm"
                 and dialog["library_index"] is not None) or
                all(conflict["pair_id"] in dialog["choices"]
                    for conflict in dialog["conflicts"]))
            self._draw_sync_button(
                geometry["confirm"], "Sync", scale, enabled,
                dialog.get("hover") == ("button", "confirm"))

    def _draw_sync_choice(self, bounds, label, selected, scale, hover=False):
        card = self.grid.card
        colors = getattr(card, "theme_colors", {})
        text = colors.get("regular_text", self.details.panel_text)
        fill = (colors.get("regular_selected", self.details.panel_fill)
                if selected else
                colors.get("regular_inner", self.details.panel_fill))
        if hover and not selected:
            fill, text, _outline, _outline_selected = card.native_hover_colors(
                fill, text,
                colors.get("regular_outline", text),
                colors.get("regular_outline_selected", text))
        card.draw_details_fill(
            bounds, fill, widget_radius_for(card, "regular", bounds[3]))
        if selected:
            card.draw_details_icon(
                "check", (bounds[0] + 7 * scale,
                          bounds[1] + (bounds[3] - 12 * scale) / 2,
                          12 * scale, 12 * scale),
            colors.get("regular_text_selected", text))
        card.draw_details_text(
            label, (bounds[0] + (24 if selected else 12) * scale,
                    bounds[1] + bounds[3] / 2),
            11 * scale,
            (colors.get("regular_text_selected", self.details.panel_text)
             if selected else
             text),
            max_width=max(0.0, bounds[2] - 32 * scale),
            center_y=bounds[1] + bounds[3] / 2)

    def _draw_sync_button(
            self, bounds, label, scale, enabled=True, hover=False):
        card = self.grid.card
        colors = getattr(card, "theme_colors", {})
        control_fill = colors.get(
            "regular_inner", self.details.panel_fill)
        color = colors.get("regular_text", self.details.panel_text)
        if hover and enabled:
            control_fill, color, _outline, _outline_selected = card.native_hover_colors(
                control_fill, color,
                colors.get("regular_outline", color),
                colors.get("regular_outline_selected", color))
        if not enabled:
            color = (*color[:3],
                     (color[3] if len(color) > 3 else 1.0) * .5)
        card.draw_details_fill(
            bounds, control_fill,
            widget_radius_for(card, "regular", bounds[3]))
        card.draw_details_text(
            label, (bounds[0] + bounds[2] / 2,
                    bounds[1] + bounds[3] / 2),
            11 * scale, color,
            center_x=bounds[0] + bounds[2] / 2,
            center_y=bounds[1] + bounds[3] / 2)

    def _handle_sync_dialog_event(self, event, bounds):
        dialog = self.sync_dialog
        geometry = self._sync_dialog_geometry(bounds)
        x = getattr(event, "mouse_region_x", 0)
        y = getattr(event, "mouse_region_y", 0)
        if event.type == "MOUSEMOVE":
            hover = None
            if dialog["stage"] == "confirm" and dialog["library_menu"]:
                for offset, row in enumerate(geometry["menu_rows"]):
                    index = dialog["library_scroll"] + offset
                    if (index < len(dialog["libraries"])
                            and _rect_hit(row, x, y)):
                        hover = ("library", index)
                        break
            elif dialog["stage"] == "conflicts":
                for index, _row, library_button, preset_button in geometry["rows"]:
                    conflict = dialog["conflicts"][index]
                    if _rect_hit(library_button, x, y):
                        hover = ("choice", conflict["pair_id"], "library")
                        break
                    if _rect_hit(preset_button, x, y):
                        hover = ("choice", conflict["pair_id"], "preset")
                        break
            if hover is None and _rect_hit(geometry["cancel"], x, y):
                hover = ("button", "cancel")
            if (hover is None and dialog["stage"] in {"confirm", "conflicts"}
                    and _rect_hit(geometry["confirm"], x, y)):
                hover = ("button", "confirm")
            changed = hover != dialog.get("hover")
            dialog["hover"] = hover
            return True, changed
        if event.type in {"WHEELUPMOUSE", "WHEELDOWNMOUSE"}:
            if dialog["stage"] == "conflicts" and _rect_hit(
                    geometry["list_viewport"], x, y):
                direction = -1 if event.type == "WHEELUPMOUSE" else 1
                dialog["conflict_scroll"] = min(
                    max(0, dialog["conflict_scroll"] + direction),
                    max(0, len(dialog["conflicts"]) -
                        geometry["visible_rows"]))
            elif dialog.get("library_menu") and _rect_hit(
                    geometry["library_menu"], x, y):
                direction = -1 if event.type == "WHEELUPMOUSE" else 1
                dialog["library_scroll"] = min(
                    max(0, dialog["library_scroll"] + direction),
                    max(0, len(dialog["libraries"]) -
                        len(geometry["menu_rows"])))
            return True, True
        if event.type != "LEFTMOUSE" or event.value != "PRESS":
            return True, False
        if dialog["stage"] == "confirm":
            if dialog["library_menu"]:
                for offset, row in enumerate(geometry["menu_rows"]):
                    if _rect_hit(row, x, y):
                        index = dialog["library_scroll"] + offset
                        if index < len(dialog["libraries"]):
                            dialog["library_index"] = index
                        dialog["library_menu"] = False
                        return True, True
                dialog["library_menu"] = False
                return True, True
            if _rect_hit(geometry["selector"], x, y):
                dialog["library_menu"] = True
                dialog["library_scroll"] = min(
                    dialog["library_scroll"],
                    max(0, len(dialog["libraries"]) -
                        len(geometry["menu_rows"])))
                return True, True
        if _rect_hit(geometry["cancel"], x, y):
            self.sync_dialog = None
            return True, True
        if dialog["stage"] == "conflicts":
            for index, _row, library_button, preset_button in geometry["rows"]:
                conflict = dialog["conflicts"][index]
                if _rect_hit(library_button, x, y):
                    dialog["choices"][conflict["pair_id"]] = "library"
                    return True, True
                if _rect_hit(preset_button, x, y):
                    dialog["choices"][conflict["pair_id"]] = "preset"
                    return True, True
        if _rect_hit(geometry["confirm"], x, y):
            if (dialog["stage"] == "confirm"
                    and dialog["library_index"] is not None):
                self._plan_sync()
                return True, True
            if (dialog["stage"] == "conflicts"
                    and all(conflict["pair_id"] in dialog["choices"]
                            for conflict in dialog["conflicts"])):
                self._execute_sync()
                return True, True
        return True, False

    def _plan_sync(self):
        dialog = self.sync_dialog
        if not self._sync_ready():
            dialog.update(
                stage="message", message=self._sync_update_message())
            return
        callback = self._sync_callback("plan_library_sync")
        if callback is None or self._sync_context is None:
            dialog.update(stage="message",
                          message="Sync is unavailable in this manager.")
            return
        if dialog["library_index"] is None:
            return
        library_path = dialog["libraries"][dialog["library_index"]][1]
        try:
            plan = callback(self._sync_context, library_path)
            conflicts = tuple(plan.conflicts)
            conflict_ids = tuple(
                item.get("pair_id") if isinstance(item, dict) else None
                for item in conflicts)
            if (not all(
                    isinstance(item, dict)
                    and isinstance(item.get("pair_id"), str)
                    and bool(item["pair_id"])
                    and isinstance(item.get("name"), str)
                    for item in conflicts)
                    or len(set(conflict_ids)) != len(conflict_ids)):
                raise ValueError("Invalid Sync plan")
        except Exception as error:
            dialog.update(
                stage="message", message=self._sync_plan_error(error))
            return
        dialog["plan"] = plan
        dialog["conflicts"] = conflicts
        dialog["choices"] = {}
        dialog["conflict_scroll"] = 0
        if conflicts:
            dialog["stage"] = "conflicts"
        else:
            self._execute_sync()

    def _execute_sync(self):
        dialog = self.sync_dialog
        if not self._sync_ready():
            dialog.update(
                stage="message", message=self._sync_update_message())
            return
        callback = self._sync_callback("execute_library_sync")
        if callback is None or self._sync_context is None:
            dialog.update(stage="message",
                          message="Sync is unavailable in this manager.")
            return
        library_path = dialog["libraries"][dialog["library_index"]][1]
        choices = (
            {key: value for key, value in dialog["choices"].items()}
            if dialog["conflicts"] else None)
        try:
            result = callback(
                self._sync_context, library_path, dialog["plan"],
                choices=choices)
        except Exception as error:
            prefix = "Selected asset library is unavailable: "
            if isinstance(error, BaseException) and str(error).startswith(prefix):
                dialog.update(
                    stage="message",
                    message=self._sync_plan_error(error))
                return
            refresh_message = self._refresh_synced_records()
            message = (
                "Sync stopped. Some themes may already be updated. "
                "Review and try again.")
            if refresh_message:
                message = f"{message} {refresh_message}"
            dialog.update(
                stage="message", message=message)
            return
        status = result.get("status") if isinstance(result, dict) else None
        count = result.get("count") if isinstance(result, dict) else None
        if (not isinstance(status, str)
                or status not in {"synced", "pending"}
                or not isinstance(count, int) or count < 0):
            dialog.update(
                stage="message",
                message="Sync did not complete. Review files and try again.")
            return
        refresh_message = self._refresh_synced_records()
        if status == "pending":
            message = "Update pending. One location is unavailable."
        else:
            message = f"Sync complete. {count or 0} themes updated."
        if refresh_message:
            message = f"{message} {refresh_message}"
        dialog.update(stage="result", message=message)

    def _refresh_synced_records(self):
        if self.refresh_callback is None or self._sync_context is None:
            return "Themes could not refresh. Reopen manager."
        selected = self.grid.selected_record
        preferred = selected.get("filepath") if selected else None
        try:
            records = self.refresh_callback(self._sync_context, preferred)
            self.grid.replace_records(records, preferred)
            self.details.set_record(self.grid.selected_record)
            self.prepare_resize(self._geometry_from_current())
        except Exception:
            return "Themes could not refresh. Reopen manager."
        return ""

    def _geometry_from_current(self):
        return self._last_content_rect or (0, 0, 0, 0)

    def handle_escape(self, event, content_rect):
        if self.context_menu is not None:
            self.context_menu = None
            return True, True
        if self.sync_dialog is not None:
            if self.sync_dialog.get("library_menu"):
                self.sync_dialog["library_menu"] = False
                return True, True
            self.sync_dialog = None
            return True, True
        if getattr(self.details, "tag_editing", False):
            geometry = self._geometry(content_rect)
            header_center = self._header_center(geometry)
            handled, changed = self.details.handle_tag_edit_event(
                event, geometry.details, self.ui_scale, self.details_open,
                self.grid, header_center)
            if handled:
                self.details.set_record(self.grid.selected_record)
                if changed:
                    self.prepare_resize(content_rect)
                return True, changed
        if self.toolbar is None:
            return False, False
        geometry = self._geometry(content_rect)
        handled, changed = self.toolbar.handle_event(
            event, geometry.toolbar, geometry.gallery)
        if changed:
            self.prepare_resize(content_rect)
        return handled, changed

    def _set_details_open(self, value, content_rect):
        if value == self.details_open:
            return
        was_open = self.details_open
        self.details_open = value
        try:
            self.prepare_resize(content_rect)
        except Exception:
            self.details_open = was_open
            raise

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.cancel_all_apply_requests()
        self.apply_request = None
        self.file_action_request = None
        self.theme_action_request = None
        self.sync_dialog = None
        self._sync_context = None
        try:
            self.details.close()
        finally:
            try:
                if self.sidebar is not None:
                    self.sidebar.close()
            finally:
                self.grid.close()


def _rect_hit(rect, x, y):
    left, bottom, width, height = rect
    return left <= x < left + width and bottom <= y < bottom + height
