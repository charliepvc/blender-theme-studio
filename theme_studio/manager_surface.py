"""Minimal floating manager surface for a Blender 3D View region."""

from dataclasses import dataclass
import hashlib
import os
from pathlib import Path

_MIN_WIDTH = 802.0
_MIN_HEIGHT = 346.0 + 44.0 + 34.0
_INITIAL_WIDTH = 901.0
_INITIAL_HEIGHT = 480.0 + 44.0 + 34.0
_RESIZE_EDGE = 16.0
_MOVE_BAND = 18.0
_GRIP_SIZE = 12.0
_PANEL_BUTTONS = {
    "LEFTMOUSE", "MIDDLEMOUSE", "RIGHTMOUSE", "BUTTON4MOUSE",
    "BUTTON5MOUSE", "BUTTON6MOUSE", "BUTTON7MOUSE",
}
_PANEL_WHEELS = {
    "WHEELUPMOUSE", "WHEELDOWNMOUSE", "WHEELINMOUSE", "WHEELOUTMOUSE",
}


@dataclass(frozen=True)
class SurfaceGeometry:
    bounds: tuple[float, float, float, float]
    content_rect: tuple[float, float, float, float]


def surface_geometry(region_width, region_height, ui_scale, bounds=None):
    region_width, region_height = max(0.0, region_width), max(0.0, region_height)
    scale = max(0.0, ui_scale)
    min_width = min(_MIN_WIDTH * scale, region_width)
    min_height = min(_MIN_HEIGHT * scale, region_height)
    if bounds is None:
        width = min(max(_INITIAL_WIDTH * scale, min_width), region_width)
        height = min(max(_INITIAL_HEIGHT * scale, min_height), region_height)
        bounds = ((region_width - width) / 2, (region_height - height) / 2,
                  width, height)
    else:
        x, y, width, height = bounds
        width = min(max(min_width, width), region_width)
        height = min(max(min_height, height), region_height)
        bounds = (
            min(max(0.0, x), region_width - width),
            min(max(0.0, y), region_height - height),
            width, height)
    return SurfaceGeometry(bounds, bounds)


def resize_edges(bounds, x, y, ui_scale):
    left, bottom, width, height = bounds
    right, top = left + width, bottom + height
    edge = _RESIZE_EDGE * max(0.0, ui_scale)
    horizontal = (
        ("LEFT", abs(x - left) <= edge),
        ("RIGHT", abs(x - right) <= edge),
    )
    vertical = (
        ("BOTTOM", abs(y - bottom) <= edge),
        ("TOP", abs(y - top) <= edge),
    )
    return frozenset(
        edge
        for edge, hit in (*horizontal, *vertical)
        if hit and (
            any(x_hit for _, x_hit in horizontal)
            and any(y_hit for _, y_hit in vertical)))


def resize_surface_bounds(bounds, edges, dx, dy, region_width,
                           region_height, ui_scale):
    geometry = surface_geometry(region_width, region_height, ui_scale, bounds)
    x, y, width, height = geometry.bounds
    right, top = x + width, y + height
    min_width = min(_MIN_WIDTH * max(0.0, ui_scale), region_width)
    min_height = min(_MIN_HEIGHT * max(0.0, ui_scale), region_height)
    if "LEFT" in edges:
        x = min(max(0.0, x + dx), right - min_width)
        width = right - x
    elif "RIGHT" in edges:
        width = min(max(min_width, width + dx), region_width - x)
    if "BOTTOM" in edges:
        y = min(max(0.0, y + dy), top - min_height)
        height = top - y
    elif "TOP" in edges:
        height = min(max(min_height, height + dy), region_height - y)
    return (x, y, width, height)


def move_band_hit(bounds, x, y, ui_scale):
    left, bottom, width, height = bounds
    right, top = left + width, bottom + height
    scale = max(0.0, ui_scale)
    edge = _RESIZE_EDGE * scale
    return (left + edge <= x < right - edge
            and top - _MOVE_BAND * scale < y <= top)


def move_surface_bounds(bounds, dx, dy, region_width, region_height, ui_scale):
    geometry = surface_geometry(region_width, region_height, ui_scale, bounds)
    x, y, width, height = geometry.bounds
    return (min(max(0.0, x + dx), region_width - width),
            min(max(0.0, y + dy), region_height - height),
            width, height)


def resize_grip_vertices(bounds, ui_scale):
    x, y, width, height = bounds
    scale = max(0.0, ui_scale)
    span = min(_GRIP_SIZE * scale, width, height)
    if span <= 0:
        return ()
    right, bottom = x + width, y
    half_width = min(0.7 * scale, span / 8)
    diagonal = 2 ** -0.5 * half_width
    vertices = []
    for index in range(3):
        offset = 2 * scale + index * span / 4
        start = (right - span + offset, bottom + 2 * scale)
        end = (right - 2 * scale, bottom + span - offset)
        a = (start[0] - diagonal, start[1] + diagonal)
        b = (end[0] - diagonal, end[1] + diagonal)
        c = (end[0] + diagonal, end[1] - diagonal)
        d = (start[0] + diagonal, start[1] - diagonal)
        vertices.extend((a, b, c, a, c, d))
    return tuple(vertices)


def paint_surface(geometry, color, shader, gpu, batch_for_shader, ui_scale=1.0,
                  background_drawer=None):
    x, y, width, height = geometry.bounds
    previous_blend = gpu.state.blend_get()
    try:
        gpu.state.blend_set("NONE")
        if callable(background_drawer):
            background_drawer(geometry.bounds, color)
        else:
            shader.bind()
            shader.uniform_float("color", color)
            batch = batch_for_shader(
                shader, "TRI_FAN",
                {"pos": ((x, y), (x + width, y),
                         (x + width, y + height), (x, y + height))})
            batch.draw(shader)
        vertices = resize_grip_vertices(geometry.bounds, ui_scale)
        if vertices:
            rgb = color[:3]
            grip = ((1.0, 1.0, 1.0, 0.48)
                    if sum(rgb) / 3 < 0.5
                    else (0.0, 0.0, 0.0, 0.4))
            gpu.state.blend_set("ALPHA")
            shader.bind()
            shader.uniform_float("color", grip)
            batch_for_shader(shader, "TRIS", {"pos": vertices}).draw(shader)
    finally:
        gpu.state.blend_set(previous_blend)


def _same_region(left, right):
    for first, second in zip(left, right):
        if first is second:
            continue
        try:
            pointer_a = getattr(first, "as_pointer", None)
            pointer_b = getattr(second, "as_pointer", None)
            if callable(pointer_a) and callable(pointer_b):
                if pointer_a() == pointer_b():
                    continue
        except (ReferenceError, RuntimeError):
            return False
        return False
    return True


def _origin_is_valid(runtime):
    try:
        window = runtime.window
        area = runtime.area
        region = runtime.region
        if area.type != "VIEW_3D" or region.type != "WINDOW":
            return False
        if not any(_same_region((window,), (item,))
                   for item in runtime.bpy.context.window_manager.windows):
            return False
        if not any(_same_region((area,), (item,)) for item in window.screen.areas):
            return False
        if not any(_same_region((region,), (item,)) for item in area.regions):
            return False
        return True
    except (AttributeError, ReferenceError, RuntimeError, TypeError):
        return False


_runtime = None
_classes = ()
_load_handler = None
_menu_callback = None


def suspend_active_input():
    if _runtime is not None and _runtime.suspend_input():
        return _runtime
    return None


def resume_active_input(runtime_token):
    if _runtime is not runtime_token:
        return False
    return _runtime.resume_input()


def refresh_active_content(context, filepath, runtime_token):
    if (_runtime is not runtime_token or _runtime.content is None):
        return False
    refresh = getattr(_runtime.content, "refresh_after_import", None)
    if not callable(refresh):
        return False
    refresh(context, filepath)
    _runtime.area.tag_redraw()
    return True


def refresh_deleted_content(context, runtime_token):
    if (_runtime is not runtime_token or _runtime.content is None):
        return False
    refresh = getattr(_runtime.content, "refresh_after_delete", None)
    if not callable(refresh):
        return False
    refresh(context)
    _runtime.area.tag_redraw()
    return True


def acknowledge_applied(
        runtime_token, nonce, filepath, digest, current_digest, snapshot):
    if (_runtime is not runtime_token or _runtime.closed
            or _runtime.content is None):
        return False
    acknowledge = getattr(_runtime.content, "acknowledge_applied", None)
    try:
        return bool(callable(acknowledge) and acknowledge(
            nonce, filepath, digest, runtime_token, current_digest,
            snapshot))
    except Exception:
        return False


class _SurfaceRuntime:
    def __init__(self, bpy, gpu, shader, batch_factory, context, content=None):
        self.bpy = bpy
        self.gpu = gpu
        self.shader = shader
        self.batch_factory = batch_factory
        self.window, self.area, self.region = (
            context.window, context.area, context.region)
        self.ui_scale = context.preferences.system.ui_scale
        self.content = content
        self.geometry = self.layout_geometry()
        self.pointer_capture = None
        self.input_suspended = False
        space = context.preferences.themes[0].file_browser.space
        self.color = (*space.back[:3], 1.0)
        self.handler = None
        self.closed = False
        self._prepare_content_resize()

    def layout_geometry(self, bounds=None):
        geometry = surface_geometry(
            self.region.width, self.region.height, self.ui_scale, bounds)
        content_rect = getattr(self.content, "surface_content_rect", None)
        if callable(content_rect):
            geometry = SurfaceGeometry(
                geometry.bounds,
                content_rect(geometry.bounds, self.ui_scale))
        return geometry

    def _prepare_content_resize(self):
        prepare_resize = getattr(self.content, "prepare_resize", None)
        if callable(prepare_resize):
            prepare_resize(self.geometry.content_rect)

    def draw(self):
        if self.closed:
            return
        if not _origin_is_valid(self):
            self.finish()
            return
        context = self.bpy.context
        try:
            current = (context.window, context.area, context.region)
        except (AttributeError, ReferenceError, RuntimeError):
            return
        if not _same_region((self.window, self.area, self.region), current):
            return
        self.ui_scale = context.preferences.system.ui_scale
        self.geometry = self.layout_geometry(self.geometry.bounds)
        previous_test = self.gpu.state.depth_test_get()
        previous_mask = self.gpu.state.depth_mask_get()
        try:
            refresh_theme = getattr(self.content, "refresh_theme", None)
            if callable(refresh_theme):
                colors = refresh_theme(context)
                surface = colors.get("surface")
                if surface is not None:
                    self.color = (*surface[:3], 1.0)
            set_draw_context = getattr(self.content, "set_draw_context", None)
            if callable(set_draw_context):
                set_draw_context(context)
            self.gpu.state.depth_test_set("NONE")
            self.gpu.state.depth_mask_set(False)
            background_drawer = getattr(
                self.content, "draw_surface_background", None)
            paint_surface(
                self.geometry, self.color, self.shader,
                self.gpu, self.batch_factory, self.ui_scale,
                background_drawer)
            if self.content is not None:
                draw_chrome = getattr(
                    self.content, "draw_surface_chrome", None)
                if callable(draw_chrome):
                    draw_chrome(self.geometry.bounds, self.ui_scale)
                self.content.draw(self.geometry.content_rect)
        except Exception:
            self.finish()
            raise
        finally:
            self.gpu.state.depth_mask_set(previous_mask)
            self.gpu.state.depth_test_set(previous_test)

    def update_pointer(self, x, y):
        mode, edges, start_x, start_y, start_bounds = self.pointer_capture
        if mode == "RESIZE":
            bounds = resize_surface_bounds(
                start_bounds, edges, x - start_x, y - start_y,
                self.region.width, self.region.height, self.ui_scale)
        else:
            bounds = move_surface_bounds(
                start_bounds, x - start_x, y - start_y,
                self.region.width, self.region.height, self.ui_scale)
        self.geometry = self.layout_geometry(bounds)
        self._prepare_content_resize()

    def suspend_input(self):
        if self.closed or self.input_suspended:
            return False
        self.input_suspended = True
        return True

    def resume_input(self):
        if self.closed or not self.input_suspended:
            return False
        self.input_suspended = False
        try:
            self.area.tag_redraw()
        except (AttributeError, ReferenceError, RuntimeError):
            pass
        return True

    def finish(self):
        global _runtime
        if self.closed:
            return
        self.closed = True
        content = self.content
        cancel_request = getattr(content, "cancel_all_apply_requests", None)
        if callable(cancel_request):
            cancel_request()
        area, handler, content = self.area, self.handler, self.content
        self.handler = None
        self.content = None
        self.pointer_capture = None
        if _runtime is self:
            _runtime = None
        if handler is not None:
            try:
                self.bpy.types.SpaceView3D.draw_handler_remove(
                    handler, "WINDOW")
            except (ReferenceError, RuntimeError):
                pass
        try:
            area.tag_redraw()
        except (AttributeError, ReferenceError, RuntimeError):
            pass
        if content is not None:
            try:
                content.close()
            except Exception:
                pass
        self.window = self.area = self.region = None


def register(
        bpy_module=None, gpu_module=None, content_factory=None, *,
        operator_idname="view3d.theme_manager_surface",
        add_view_menu=True):
    global _runtime, _classes, _load_handler, _menu_callback
    if bpy_module is None:
        import bpy as bpy_module
    unregister(bpy_module)

    class VIEW3D_OT_theme_manager_surface(bpy_module.types.Operator):
        bl_idname = operator_idname
        bl_label = "Open Theme Manager Surface"

        def invoke(self, context, _event):
            global _runtime
            try:
                if (context.area is None or context.region is None
                        or context.area.type != "VIEW_3D"
                        or context.region.type != "WINDOW"):
                    self.report({"ERROR"}, "Run this from a 3D View window region.")
                    return {"CANCELLED"}
            except (AttributeError, ReferenceError, RuntimeError):
                self.report({"ERROR"}, "Run this from a 3D View window region.")
                return {"CANCELLED"}
            runtime = None
            content = None
            try:
                gpu = gpu_module
                if gpu is None:
                    import gpu
                if _runtime is not None:
                    _runtime.finish()
                shader = gpu.shader.from_builtin("UNIFORM_COLOR")
                from gpu_extras.batch import batch_for_shader
                if content_factory is not None:
                    content = content_factory(context, gpu)
                runtime = _SurfaceRuntime(
                    bpy_module, gpu, shader,
                    batch_for_shader, context, content)
                content = None
                self._surface_runtime = runtime
                _runtime = runtime
                runtime.handler = bpy_module.types.SpaceView3D.draw_handler_add(
                    runtime.draw, (), "WINDOW", "POST_PIXEL")
                context.window_manager.modal_handler_add(self)
                context.area.tag_redraw()
                return {"RUNNING_MODAL"}
            except Exception as error:
                if runtime is not None:
                    runtime.finish()
                    self._surface_runtime = None
                elif content is not None:
                    try:
                        content.close()
                    except Exception:
                        pass
                self.report({"ERROR"}, f"Could not open Theme Manager Surface: {error}")
                return {"CANCELLED"}

        def modal(self, context, event):
            runtime = getattr(self, "_surface_runtime", None)
            if runtime is None or runtime.closed:
                self._pending_delete = None
                return {"CANCELLED"}
            pending_delete = getattr(self, "_pending_delete", None)
            if pending_delete is not None and pending_delete["runtime"] is not runtime:
                self._pending_delete = None
                pending_delete = None
            if not _origin_is_valid(runtime):
                self._pending_delete = None
                self.cancel(context)
                return {"CANCELLED"}
            if runtime.input_suspended:
                if event.type == "ESC" and event.value == "PRESS":
                    pending = getattr(self, "_pending_delete", None)
                    if pending is not None and pending["runtime"] is runtime:
                        self._pending_delete = None
                        return {"PASS_THROUGH"}
                return {"PASS_THROUGH"}
            pending_delete = getattr(self, "_pending_delete", None)
            if pending_delete is not None:
                if (event.type == "LEFTMOUSE" and event.value == "RELEASE"
                        and pending_delete["runtime"] is runtime):
                    self._pending_delete = None
                    return self._invoke_pending_delete(
                        context, runtime, pending_delete["request"])
                if event.type == "ESC" and event.value == "PRESS":
                    self._pending_delete = None
                    return {"PASS_THROUGH"}
                return {"RUNNING_MODAL"}
            resized_geometry = runtime.layout_geometry(
                runtime.geometry.bounds)
            if resized_geometry != runtime.geometry:
                runtime.geometry = resized_geometry
                runtime._prepare_content_resize()
            try:
                same_window = _same_region(
                    (runtime.window,), (context.window,))
                in_origin_region = _same_region(
                    (runtime.window, runtime.area, runtime.region),
                    (context.window, context.area, context.region))
            except (AttributeError, ReferenceError, RuntimeError):
                same_window = False
                in_origin_region = False
            if (in_origin_region and runtime.pointer_capture is None
                    and event.type == "ESC"
                    and event.value == "PRESS"):
                set_event_context = getattr(
                    runtime.content, "set_event_context", None)
                if callable(set_event_context):
                    set_event_context(context)
                handle_escape = getattr(runtime.content, "handle_escape", None)
                if callable(handle_escape):
                    handled, changed = handle_escape(
                        event, runtime.geometry.content_rect)
                    if changed:
                        runtime.area.tag_redraw()
                    if handled:
                        return {"RUNNING_MODAL"}
                self.cancel(context)
                return {"CANCELLED"}
            if runtime.pointer_capture is not None:
                if not same_window:
                    runtime.pointer_capture = None
                    return {"PASS_THROUGH"}
                if event.type == "ESC" and event.value == "PRESS":
                    self.cancel(context)
                    return {"CANCELLED"}
                if event.type == "MOUSEMOVE":
                    x = event.mouse_x - runtime.region.x
                    y = event.mouse_y - runtime.region.y
                    runtime.update_pointer(x, y)
                    runtime.area.tag_redraw()
                elif event.type == "LEFTMOUSE" and event.value == "RELEASE":
                    x = event.mouse_x - runtime.region.x
                    y = event.mouse_y - runtime.region.y
                    runtime.update_pointer(x, y)
                    runtime.pointer_capture = None
                    runtime.area.tag_redraw()
                return {"RUNNING_MODAL"}
            if (in_origin_region
                    and getattr(runtime.content, "sync_dialog_open", False)
                    and event.type in (_PANEL_BUTTONS | _PANEL_WHEELS)):
                cx, cy, cw, ch = runtime.geometry.content_rect
                if not (cx <= event.mouse_region_x < cx + cw
                        and cy <= event.mouse_region_y < cy + ch):
                    return {"RUNNING_MODAL"}
            if (in_origin_region and event.type == "LEFTMOUSE"
                    and event.value == "PRESS"):
                menu_contains = getattr(
                    runtime.content, "context_menu_contains", None)
                inside_context_menu = (
                    callable(menu_contains) and menu_contains(
                        event.mouse_region_x, event.mouse_region_y,
                        runtime.geometry.content_rect))
                dismiss = getattr(
                    runtime.content, "dismiss_context_menu", None)
                if (not inside_context_menu
                        and callable(dismiss) and dismiss()):
                    runtime.area.tag_redraw()
                    return {"RUNNING_MODAL"}
                x, y = event.mouse_region_x, event.mouse_region_y
                edges = resize_edges(
                    runtime.geometry.bounds, x, y, runtime.ui_scale)
                if edges:
                    runtime.pointer_capture = (
                        "RESIZE", edges, x, y, runtime.geometry.bounds)
                    return {"RUNNING_MODAL"}
                pointer_action = getattr(
                    runtime.content, "surface_pointer_action", None)
                action = (
                    pointer_action(
                        x, y, runtime.geometry.bounds, runtime.ui_scale)
                    if callable(pointer_action) else None)
                if action in {"SYNC", "IMPORT", "EXPORT"}:
                    set_event_context = getattr(
                        runtime.content, "set_event_context", None)
                    if callable(set_event_context):
                        set_event_context(context)
                    handle_surface_action = getattr(
                        runtime.content, "handle_surface_action", None)
                    if callable(handle_surface_action):
                        handled, changed = handle_surface_action(
                            action, context, runtime.geometry.content_rect)
                        if changed:
                            runtime.area.tag_redraw()
                        if action in {"IMPORT", "EXPORT"}:
                            file_request = getattr(
                                runtime.content, "file_action_request", None)
                            if file_request is not None:
                                runtime.content.file_action_request = None
                                return self._handoff_file_action(
                                    context, runtime, file_request)
                        if handled:
                            return {"RUNNING_MODAL"}
                if action == "CLOSE":
                    self.cancel(context)
                    return {"CANCELLED"}
                if (action == "MOVE" or (
                        not callable(pointer_action) and move_band_hit(
                            runtime.geometry.bounds, x, y, runtime.ui_scale))):
                    runtime.pointer_capture = (
                        "MOVE", frozenset(), x, y, runtime.geometry.bounds)
                    return {"RUNNING_MODAL"}
            if runtime.content is not None and in_origin_region:
                set_event_context = getattr(
                    runtime.content, "set_event_context", None)
                if callable(set_event_context):
                    set_event_context(context)
                handle_event = getattr(runtime.content, "handle_event", None)
                if callable(handle_event):
                    handled, changed = handle_event(
                        event, runtime.geometry.content_rect)
                    record = getattr(runtime.content, "apply_request", None)
                    if record is not None:
                        return self._handoff_apply(context, runtime, record)
                    file_request = getattr(
                        runtime.content, "file_action_request", None)
                    if file_request is not None:
                        runtime.content.file_action_request = None
                        return self._handoff_file_action(
                            context, runtime, file_request)
                    theme_request = getattr(
                        runtime.content, "theme_action_request", None)
                    if theme_request is not None:
                        runtime.content.theme_action_request = None
                        if theme_request.get("action") == "delete":
                            self._pending_delete = {
                                "runtime": runtime, "request": theme_request}
                            return {"RUNNING_MODAL"}
                        return self._handoff_theme_action(
                            context, runtime, theme_request)
                    if changed:
                        runtime.area.tag_redraw()
                    if handled:
                        return {"RUNNING_MODAL"}
            if in_origin_region and (
                    (event.type in _PANEL_BUTTONS
                     and event.value in {"PRESS", "RELEASE"})
                    or event.type in _PANEL_WHEELS):
                x, y, width, height = runtime.geometry.bounds
                mouse_x, mouse_y = event.mouse_region_x, event.mouse_region_y
                if (x <= mouse_x < x + width
                        and y <= mouse_y < y + height):
                    return {"RUNNING_MODAL"}
            return {"PASS_THROUGH"}

        def _handoff_apply(self, context, runtime, record):
            content = runtime.content
            content.apply_request = None
            signature = record.get("signature", "")
            try:
                digest, separator, version_build = signature.partition(":")
                version, version_separator, _build = version_build.partition(":")
                valid_signature = (
                    bool(separator) and bool(version_separator) and bool(version)
                    and len(digest) == 64
                    and len(bytes.fromhex(digest)) == 32)
            except (AttributeError, TypeError, ValueError):
                valid_signature = False
            if not valid_signature:
                cancel_all = getattr(
                    content, "cancel_all_apply_requests", None)
                if callable(cancel_all):
                    cancel_all()
                self.report(
                    {"ERROR"},
                    "Theme has no valid loaded-file signature. Reopen manager and reload themes.")
                runtime.area.tag_redraw()
                return {"RUNNING_MODAL"}

            filepath = record.get("filepath")
            if not isinstance(filepath, (str, Path)):
                cancel_all = getattr(
                    content, "cancel_all_apply_requests", None)
                if callable(cancel_all):
                    cancel_all()
                self.report(
                    {"ERROR"},
                    "Theme has no valid loaded-file signature. Reopen manager and reload themes.")
                runtime.area.tag_redraw()
                return {"RUNNING_MODAL"}
            try:
                content_digest = hashlib.sha256(
                    Path(filepath).read_bytes()).hexdigest()
            except (OSError, TypeError, ValueError):
                content_digest = ""
            if content_digest != digest:
                cancel_all = getattr(
                    content, "cancel_all_apply_requests", None)
                if callable(cancel_all):
                    cancel_all()
                self.report(
                    {"ERROR"},
                    "Theme file changed or disappeared. Reopen manager and reload themes.")
                runtime.area.tag_redraw()
                return {"RUNNING_MODAL"}

            filepath = record.get("filepath")
            try:
                canonical_path = str(Path(filepath).resolve(strict=True))
            except (OSError, RuntimeError, TypeError, ValueError):
                canonical_path = ""
            if not canonical_path:
                cancel_all = getattr(
                    content, "cancel_all_apply_requests", None)
                if callable(cancel_all):
                    cancel_all()
                self.report(
                    {"ERROR"},
                    "Theme file changed or disappeared. Reopen manager and reload themes.")
                runtime.area.tag_redraw()
                return {"RUNNING_MODAL"}
            if os.path.normcase(canonical_path) != os.path.normcase(str(filepath)):
                cancel_all = getattr(
                    content, "cancel_all_apply_requests", None)
                if callable(cancel_all):
                    cancel_all()
                self.report(
                    {"ERROR"},
                    "Theme file path changed. Reopen manager and reload themes.")
                runtime.area.tag_redraw()
                return {"RUNNING_MODAL"}

            try:
                operator = self._native_load_operator(runtime.bpy)
            except (AttributeError, KeyError, ReferenceError, RuntimeError, TypeError):
                operator = None
            if operator is None:
                cancel_all = getattr(
                    content, "cancel_all_apply_requests", None)
                if callable(cancel_all):
                    cancel_all()
                self.report(
                    {"ERROR"},
                    "Enable or update Theme Studio to use Apply.")
                runtime.area.tag_redraw()
                return {"RUNNING_MODAL"}
            begin = getattr(content, "begin_apply_request", None)
            request = None
            try:
                request = (
                    begin(canonical_path, digest, runtime)
                    if callable(begin) else None)
            except Exception:
                request = None
            supports_receipt = False

            window, area, region = runtime.window, runtime.area, runtime.region
            try:
                with context.temp_override(
                        window=window, area=area, region=region):
                    available = operator.poll()
            except Exception:
                available = False
            if not available:
                cancel = getattr(content, "cancel_apply_request", None)
                if request is not None and callable(cancel):
                    cancel(request)
                if request is not None:
                    cancel_all = getattr(
                        content, "cancel_all_apply_requests", None)
                    if callable(cancel_all):
                        cancel_all()
                self.report(
                    {"ERROR"},
                    "Theme Studio cannot load themes now. Resolve any recovery or active session, then retry.")
                runtime.area.tag_redraw()
                return {"RUNNING_MODAL"}

            kwargs = {"filepath": filepath}
            try:
                properties = operator.get_rna_type().properties
                property_names = {
                    item.identifier for item in properties}
                if "filepath" not in property_names:
                    raise ValueError("Load operator RNA changed")
                supports_receipt = (
                    request is not None
                    and all(name in property_names for name in (
                        "manager_receipt_runtime",
                        "manager_receipt_nonce",
                        "manager_source_digest",
                        "manager_runtime_token")))
            except Exception:
                supports_receipt = False
            if not supports_receipt:
                cancel = getattr(content, "cancel_apply_request", None)
                if request is not None and callable(cancel):
                    cancel(request)
                if request is not None:
                    cancel_all = getattr(
                        content, "cancel_all_apply_requests", None)
                    if callable(cancel_all):
                        cancel_all()
            else:
                kwargs.update(
                    manager_receipt_runtime=(
                        f"{__package__}.manager_runtime"),
                    manager_receipt_nonce=request,
                    manager_source_digest=digest,
                    manager_runtime_token=str(id(runtime)))
            try:
                with context.temp_override(
                        window=window, area=area, region=region):
                    operator("INVOKE_DEFAULT", **kwargs)
            except Exception as error:
                cancel = getattr(content, "cancel_apply_request", None)
                if request is not None and callable(cancel):
                    cancel(request)
                if request is not None:
                    cancel_all = getattr(
                        content, "cancel_all_apply_requests", None)
                    if callable(cancel_all):
                        cancel_all()
                self.report({"ERROR"}, f"Could not start theme loading: {error}")
                runtime.area.tag_redraw()
                return {"RUNNING_MODAL"}
            runtime.area.tag_redraw()
            return {"RUNNING_MODAL"}

        @staticmethod
        def _native_load_operator(bpy_module):
            operator = bpy_module.ops.theme_studio.load_native_theme
            operator.get_rna_type()
            return operator

        def _handoff_file_action(self, context, runtime, request):
            try:
                namespace = runtime.bpy.ops.theme_studio
                if request == "export-unavailable":
                    self.report(
                        {"ERROR"},
                        "Select a theme with a valid loaded-file signature before exporting.")
                    return {"RUNNING_MODAL"}
                action = request if isinstance(request, str) else request["action"]
                if action == "import":
                    operator = namespace.manager_import_xml
                    operator.get_rna_type()
                    operator(
                        "INVOKE_DEFAULT",
                        manager_runtime_module=f"{__package__}.manager_runtime")
                else:
                    record = request["record"]
                    signature = record.get("signature", "")
                    digest = signature.partition(":")[0]
                    if len(digest) != 64 or len(bytes.fromhex(digest)) != 32:
                        raise ValueError("Selected theme has no valid file signature.")
                    operator = namespace.manager_export_selected_xml
                    operator.get_rna_type()
                    operator(
                        "INVOKE_DEFAULT",
                        source_filepath=record["filepath"],
                        source_digest=digest,
                        manager_runtime_module=(
                            f"{__package__}.manager_runtime"))
            except Exception as error:
                self.report({"ERROR"}, f"Could not open theme file selector: {error}")
            runtime.area.tag_redraw()
            return {"RUNNING_MODAL"}

        def _handoff_theme_action(self, context, runtime, request):
            try:
                namespace = runtime.bpy.ops.theme_studio
                if request["action"] == "edit":
                    try:
                        operator = namespace.manager_edit_theme
                        operator.get_rna_type()
                    except (AttributeError, KeyError, ReferenceError,
                            RuntimeError, TypeError) as error:
                        raise RuntimeError(
                            "Update Theme Studio to use Edit Theme.") from error
                else:
                    operator = {
                        "duplicate": namespace.manager_duplicate_theme,
                        "delete": namespace.manager_delete_theme,
                    }[request["action"]]
                    operator.get_rna_type()
                if request["action"] == "edit":
                    with context.temp_override(
                            window=runtime.window, area=runtime.area,
                            region=runtime.region):
                        if not operator.poll():
                            raise RuntimeError(
                                "Theme Studio cannot edit themes now.")
                operator(
                    "INVOKE_DEFAULT",
                    source_filepath=request["record"]["filepath"],
                    source_digest=request["source_digest"],
                    manager_runtime_module=f"{__package__}.manager_runtime")
            except Exception as error:
                self.report({"ERROR"}, f"Could not open theme action: {error}")
            runtime.area.tag_redraw()
            return {"RUNNING_MODAL"}

        def _invoke_pending_delete(self, context, runtime, request):
            if (runtime is not self._surface_runtime or runtime.closed
                    or _runtime is not runtime or runtime.input_suspended
                    or not _origin_is_valid(runtime)):
                return {"RUNNING_MODAL"}
            if not _same_region(
                    (runtime.window, runtime.area, runtime.region),
                    (context.window, context.area, context.region)):
                self._pending_delete = None
                return {"RUNNING_MODAL"}
            return self._handoff_theme_action(context, runtime, request)

        def cancel(self, _context):
            global _runtime
            self._pending_delete = None
            runtime = getattr(self, "_surface_runtime", None)
            self._surface_runtime = None
            if runtime is not None:
                runtime.finish()
                if _runtime is runtime:
                    _runtime = None

    try:
        bpy_module.utils.register_class(VIEW3D_OT_theme_manager_surface)
        _classes = (VIEW3D_OT_theme_manager_surface,)

        if add_view_menu:
            def draw_view_menu(self, _context):
                layout = self.layout
                layout.operator_context = "INVOKE_REGION_WIN"
                layout.operator(operator_idname)

            _menu_callback = draw_view_menu
            bpy_module.types.VIEW3D_MT_view.append(draw_view_menu)

        def close_on_load(_unused):
            if _runtime is not None:
                _runtime.finish()

        _load_handler = close_on_load
        bpy_module.app.handlers.load_pre.append(close_on_load)
    except Exception:
        unregister(bpy_module)
        raise


def unregister(bpy_module=None):
    global _runtime, _classes, _load_handler, _menu_callback
    if bpy_module is None:
        try:
            import bpy as bpy_module
        except ImportError:
            return
    if _runtime is not None:
        _runtime.finish()
    if _menu_callback is not None:
        try:
            bpy_module.types.VIEW3D_MT_view.remove(_menu_callback)
        except (AttributeError, ReferenceError, RuntimeError, ValueError):
            pass
        _menu_callback = None
    if _load_handler is not None:
        try:
            handlers = bpy_module.app.handlers.load_pre
            if _load_handler in handlers:
                handlers.remove(_load_handler)
        except (AttributeError, ReferenceError, RuntimeError):
            pass
        _load_handler = None
    for cls in reversed(_classes):
        try:
            bpy_module.utils.unregister_class(cls)
        except (RuntimeError, ValueError):
            pass
    _classes = ()
