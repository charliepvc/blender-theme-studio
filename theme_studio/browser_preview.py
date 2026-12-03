"""Pure renderer for accepted native theme-browser miniature."""

import math
import xml.etree.ElementTree as ET
from math import ceil


def _color(node, attribute, background=None, force_opaque=False):
    value = node.get(attribute) if node is not None else None
    if not value or len(value) not in (7, 9) or value[0] != "#":
        return None
    try:
        channels = bytes.fromhex(value[1:])
    except ValueError:
        return None
    rgb = tuple(channel / 255 for channel in channels[:3])
    if len(channels) == 4 and channels[3] < 255 and not force_opaque:
        if background is None:
            return None
        alpha = channels[3] / 255
        rgb = tuple(c * alpha + base * (1 - alpha) for c, base in zip(rgb, background))
    return rgb


def _array_color(value, background=None, force_opaque=False):
    if not isinstance(value, (list, tuple)) or len(value) not in (3, 4):
        return None
    rgb = tuple(float(channel) for channel in value[:3])
    if len(value) == 4 and value[3] < 1 and not force_opaque:
        if background is None:
            return None
        alpha = float(value[3])
        rgb = tuple(channel * alpha + base * (1 - alpha) for channel, base in zip(rgb, background))
    return rgb


# Renderer and color extraction are copied from the reviewed accepted prototype without visual changes.
def _theme_colors(xml_bytes, baseline=None):
    if b"<!DOCTYPE" in xml_bytes.upper() or b"<!ENTITY" in xml_bytes.upper():
        return None
    try:
        root = ET.fromstring(xml_bytes)
        if root.tag != "bpy":
            return None
        theme = root.find("Theme")
        if theme is None or root.find("ThemeStyle") is None:
            return None
        ui = theme.find("./user_interface/ThemeUserInterface")
        topbar = theme.find("./topbar/ThemeTopBar/space/ThemeSpaceGeneric")
        statusbar = theme.find("./statusbar/ThemeStatusBar/space/ThemeSpaceGeneric")
        properties = theme.find("./properties/ThemeProperties/space/ThemeSpaceGeneric")
        view = theme.find("./view_3d/ThemeView3D")
        view_space = view.find("./space/ThemeSpaceGradient") if view is not None else None
        gradient = view_space.find("./gradients/ThemeGradientColors") if view_space is not None else None
        outliner_theme = theme.find("./outliner/ThemeOutliner")
        outliner_space = theme.find("./outliner/ThemeOutliner/space/ThemeSpaceGeneric")
        dopesheet_space = theme.find("./dopesheet_editor/ThemeDopeSheet/space/ThemeSpaceGeneric")
        baseline = baseline or {}

        def default(*path):
            value = baseline
            for part in path:
                value = value.get(part) if isinstance(value, dict) else None
            return value

        def color(node, attribute, fallback, backdrop=None, force_opaque=False):
            if node is not None and node.get(attribute) is not None:
                return _color(node, attribute, backdrop, force_opaque)
            return _array_color(fallback, backdrop, force_opaque)

        # Blender's separate editor regions consume RGB; C defaults may carry unused alpha.
        def solid_color(node, attribute, fallback):
            return color(node, attribute, fallback, force_opaque=True)

        gradient_defaults = default("view_3d", "space", "gradients") or {}
        background_type = gradient.get("background_type") if gradient is not None else None
        background_type = background_type or gradient_defaults.get("background_type", "SINGLE_COLOR")
        gradient_low = color(gradient, "gradient", gradient_defaults.get("gradient"))
        gradient_high = color(gradient, "high_gradient", gradient_defaults.get("high_gradient"))
        if gradient_low is None and gradient_high is None:
            return {}
        gradient_low = gradient_low or gradient_high
        gradient_high = gradient_high or gradient_low
        view_base = gradient_high if background_type == "SINGLE_COLOR" else gradient_low
        regular = ui.find("./wcol_regular/ThemeWidgetColors") if ui is not None else None
        box = ui.find("./wcol_box/ThemeWidgetColors") if ui is not None else None
        if regular is None and ui is not None:
            regular = ui.find("./wcol_regular")
        if box is None and ui is not None:
            box = ui.find("./wcol_box")
        colors = {"view": view_base, "view_high": gradient_high, "background_type": background_type}
        colors["view_low"] = gradient_low
        topbar_back = color(topbar, "back", default("topbar", "space", "back"), view_base) or view_base
        colors["header"] = (color(topbar, "header", default("topbar", "space", "header"), topbar_back)
                            or color(view_space, "header", default("view_3d", "space", "header"), view_base)
                            or topbar_back)
        colors["header_text"] = (color(topbar, "text", default("topbar", "space", "text"), topbar_back)
                                 or color(view_space, "text", default("view_3d", "space", "text"), view_base)
                                 or topbar_back)
        colors["view_header"] = (
            color(view_space, "header", default("view_3d", "space", "header"), view_base)
            or view_base)
        colors["statusbar"] = color(statusbar, "back", default("statusbar", "space", "back"), view_base)
        colors["status_text"] = color(statusbar, "text", default("statusbar", "space", "text"), colors["statusbar"])
        panel = (color(properties, "back", default("properties", "space", "back"), view_base)
                 or color(ui, "panel_back", default("user_interface", "panel_back"), view_base)
                 or color(box, "inner", default("user_interface", "wcol_box", "inner"), view_base)
                 or color(regular, "inner", default("user_interface", "wcol_regular", "inner"), view_base))
        if panel is not None:
            colors["panel"] = panel
        text = (color(properties, "text", default("properties", "space", "text"), panel)
                or color(ui, "panel_text", default("user_interface", "panel_text"), panel)
                or color(view_space, "text", default("view_3d", "space", "text"), panel)
                or color(topbar, "text", default("topbar", "space", "text"), panel)
                or color(regular, "text", default("user_interface", "wcol_regular", "text"), panel))
        if text is not None:
            colors["text"] = text
        for role, attribute in (("active", "object_active"), ("selected", "object_selected")):
            value = color(view, attribute, default("view_3d", attribute), view_base)
            if value is not None:
                colors[role] = value
        grid = color(view, "grid", default("view_3d", "grid"), view_base)
        major_grid = color(view, "grid_major", default("view_3d", "grid_major"), view_base)
        if grid is not None:
            colors["grid"] = grid
        if major_grid is not None:
            colors["grid_major"] = major_grid
        outliner_back = color(
            outliner_space, "back", default("outliner", "space", "back"),
            topbar_back)
        outliner_text = color(
            outliner_space, "text", default("outliner", "space", "text"),
            outliner_back)
        outliner_header = color(
            outliner_space, "header", default("outliner", "space", "header"),
            outliner_back)
        selected_row = color(
            outliner_theme, "selected_highlight",
            default("outliner", "selected_highlight"), outliner_back)
        colors["outliner"] = outliner_back
        colors["outliner_text"] = outliner_text
        colors["outliner_header"] = outliner_header
        colors["outliner_selected"] = selected_row
        colors["outliner_active"] = color(
            outliner_theme, "active", default("outliner", "active"), outliner_back)
        colors["outliner_selected_text"] = outliner_text

        colors["manager_header"] = color(
            topbar, "header", default("topbar", "space", "header"),
            force_opaque=True) or solid_color(
                topbar, "back", default("topbar", "space", "back"))
        colors["manager_view_header"] = solid_color(
            view_space, "header", default("view_3d", "space", "header"))
        colors["manager_panel"] = (
            solid_color(properties, "back", default("properties", "space", "back"))
            or solid_color(ui, "panel_back", default("user_interface", "panel_back"))
            or solid_color(box, "inner", default("user_interface", "wcol_box", "inner"))
            or solid_color(
                regular, "inner", default("user_interface", "wcol_regular", "inner")))
        colors["manager_outliner"] = solid_color(
            outliner_space, "back", default("outliner", "space", "back"))
        colors["manager_outliner_header"] = solid_color(
            outliner_space, "header", default("outliner", "space", "header"))
        colors["manager_outliner_selected"] = color(
            outliner_theme, "selected_highlight",
            default("outliner", "selected_highlight"),
            colors["manager_outliner"])

        def widget_colors(name, attribute, backdrop=panel):
            node = ui.find(f"./{name}/ThemeWidgetColors") if ui is not None else None
            if node is None and ui is not None:
                node = ui.find(f"./{name}")
            return color(node, attribute, default("user_interface", name, attribute), backdrop)

        colors["widget_inner"] = widget_colors("wcol_regular", "inner")
        colors["widget_selected"] = widget_colors("wcol_regular", "inner_sel")
        colors["widget_text"] = widget_colors("wcol_regular", "text")
        colors["widget_text_selected"] = widget_colors("wcol_regular", "text_sel")
        colors["field_inner"] = widget_colors("wcol_numslider", "inner")
        colors["field_selected"] = widget_colors("wcol_numslider", "inner_sel")
        colors["field_text"] = widget_colors("wcol_numslider", "text")
        colors["list_selected"] = widget_colors("wcol_list_item", "inner_sel", outliner_back)
        colors["list_text_selected"] = widget_colors("wcol_list_item", "text_sel", outliner_back)

        def roundness(name, path):
            node = ui.find(f"./{name}/ThemeWidgetColors") if ui is not None else None
            if node is None and ui is not None:
                node = ui.find(f"./{name}")
            raw_value = node.get("roundness") if node is not None else None
            try:
                value = float(raw_value) if raw_value is not None else default(
                    "user_interface", path, "roundness")
            except (TypeError, ValueError):
                value = None
            return value if isinstance(value, (int, float)) and math.isfinite(value) else None

        colors["roundness"] = roundness("wcol_regular", "wcol_regular")
        colors["field_roundness"] = roundness("wcol_numslider", "wcol_numslider")
        colors["list_roundness"] = roundness("wcol_list_item", "wcol_list_item")
        common_anim = theme.find("./common/ThemeCommon/anim/ThemeCommonAnim")
        colors["playhead"] = color(
            common_anim, "playhead", default("common", "anim", "playhead"), view_base)
        colors["keyframe"] = color(
            common_anim, "keyframe", default("common", "anim", "keyframe"), view_base)
        colors["keyframe_selected"] = color(
            common_anim, "keyframe_selected",
            default("common", "anim", "keyframe_selected"), view_base)
        colors["axis_x"] = color(ui, "axis_x", default("user_interface", "axis_x"), view_base)
        colors["axis_y"] = color(ui, "axis_y", default("user_interface", "axis_y"), view_base)
        timeline_back = solid_color(
            dopesheet_space, "back", default("dopesheet_editor", "space", "back"))
        timeline_header = solid_color(
            dopesheet_space, "header", default("dopesheet_editor", "space", "header"))
        colors["timeline"] = timeline_back
        colors["timeline_header"] = timeline_header

        colors["palette"] = {
            "view": colors.get("view"),
            "panel": colors["manager_panel"],
            "selection": colors["manager_outliner_selected"],
            "text": colors["outliner_text"],
            "active": colors.get("active"),
        }
        return colors
    except (ET.ParseError, ValueError, TypeError):
        return None


def _sd(x, y, cx, cy, hx, hy, radius):
    dx = abs(x - cx) - hx + radius
    dy = abs(y - cy) - hy + radius
    return math.hypot(max(dx, 0), max(dy, 0)) + min(max(dx, dy), 0) - radius


def _mix(a, b, t):
    return tuple(a[i] * (1 - t) + b[i] * t for i in range(3))


def _cov(distance):
    return max(0.0, min(1.0, 0.5 - distance))


def _paint_pixel(pixels, size, x, y, color, coverage):
    index = (y * size + x) * 4
    alpha = pixels[index + 3]
    if alpha <= 0 or coverage <= 0:
        return
    coverage = min(coverage, 1.0)
    for channel in range(3):
        pixels[index + channel] = color[channel] * alpha * coverage + pixels[index + channel] * (1 - coverage)


def _paint_line(pixels, size, color, start, end, width=1.0, clip=None):
    x1, y1 = start
    x2, y2 = end
    dx, dy = x2 - x1, y2 - y1
    length_squared = dx * dx + dy * dy
    left, top, right, bottom = clip or (0, 0, size, size)
    padding = max(1, ceil(width / 2))
    for y in range(max(top, int(min(y1, y2) - padding)), min(bottom, int(max(y1, y2) + padding + 1))):
        for x in range(max(left, int(min(x1, x2) - padding)), min(right, int(max(x1, x2) + padding + 1))):
            t = max(0.0, min(1.0, ((x + 0.5 - x1) * dx + (y + 0.5 - y1) * dy) / length_squared))
            distance = math.hypot(x + 0.5 - x1 - t * dx, y + 0.5 - y1 - t * dy)
            _paint_pixel(pixels, size, x, y, color, _cov(distance - width / 2))


def _fill_polygon(pixels, size, color, points, clip=None):
    left, top, right, bottom = clip or (0, 0, size, size)
    for y in range(max(top, int(min(point[1] for point in points))), min(bottom, int(max(point[1] for point in points) + 1))):
        for x in range(max(left, int(min(point[0] for point in points))), min(right, int(max(point[0] for point in points) + 1))):
            inside = False
            previous = points[-1]
            for current in points:
                if ((current[1] > y + 0.5) != (previous[1] > y + 0.5) and
                        x + 0.5 < (previous[0] - current[0]) * (y + 0.5 - current[1]) /
                        (previous[1] - current[1]) + current[0]):
                    inside = not inside
                previous = current
            if inside:
                _paint_pixel(pixels, size, x, y, color, 1.0)


def _mockup_pixels(colors, size=128):
    assert {"view", "view_high", "background_type", "header", "header_text", "statusbar",
            "status_text", "panel", "text", "active", "selected"} <= colors.keys()
    if size not in (128, 256, 384):
        raise ValueError("Preview size must be 128, 256, or 384")
    raster_scale = size / 128
    margin, radius = 6 * raster_scale, 14 * raster_scale
    header_height, tool_width, side_width = 0.12, 0.10, 0.28
    width = size - 2 * margin
    header_end = margin + header_height * width
    status_top = size - margin - 10 * raster_scale
    side_start = size - margin - side_width * width
    tool_end = margin + tool_width * width
    center_x = (tool_end + side_start) / 2
    border = _mix(colors["panel"], (0, 0, 0), 0.5)
    pixels = []
    for y in range(size):
        for x in range(size):
            distance = _sd(x + 0.5, y + 0.5, size / 2, size / 2, size / 2 - margin, size / 2 - margin, radius)
            alpha = _cov(distance)
            if alpha <= 0:
                pixels.extend((0, 0, 0, 0))
                continue
            if y < header_end:
                color = colors["header"]
            elif y >= status_top:
                color = colors["statusbar"]
            elif x < tool_end or x >= side_start:
                color = colors["panel"]
            else:
                t = (y - header_end) / max(1, size - header_end - margin)
                kind = colors["background_type"]
                if kind == "LINEAR":
                    color = _mix(colors["view_high"], colors["view"], min(1, max(0, t)))
                elif kind == "RADIAL":
                    falloff = min(1, math.hypot((x - center_x) / (70 * raster_scale),
                                                (y - 65 * raster_scale) / (70 * raster_scale)))
                    color = _mix(colors["view"], colors["view_high"], falloff)
                else:
                    color = colors["view"]
            if distance > -1.5 * raster_scale:
                color = border
            pixels.extend((color[0] * alpha, color[1] * alpha, color[2] * alpha, alpha))
    clip = (int(tool_end + raster_scale), int(header_end + raster_scale),
            int(side_start), int(status_top))

    def normalize(vector):
        length = math.sqrt(sum(component * component for component in vector))
        return tuple(component / length for component in vector)

    def dot(a, b):
        return sum(x * y for x, y in zip(a, b))

    camera, target = (5.5, -5.5, 5.2), (0, 0, 0.65)
    forward = normalize(tuple(target[i] - camera[i] for i in range(3)))
    right = normalize((forward[1], -forward[0], 0))
    up = (right[1] * forward[2] - right[2] * forward[1], right[2] * forward[0] - right[0] * forward[2], right[0] * forward[1] - right[1] * forward[0])
    center_y, focal = 70 * raster_scale, 112 * raster_scale

    def project(point):
        relative = tuple(point[i] - camera[i] for i in range(3))
        depth = dot(relative, forward)
        if depth <= 0.1:
            return None
        projection_scale = focal / depth
        return center_x + dot(relative, right) * projection_scale, center_y - dot(relative, up) * projection_scale

    def ground_line(start, end, color, width=0.5):
        start_depth = dot(tuple(start[i] - camera[i] for i in range(3)), forward)
        end_depth = dot(tuple(end[i] - camera[i] for i in range(3)), forward)
        if start_depth <= 0.1 and end_depth <= 0.1:
            return
        if start_depth <= 0.1 or end_depth <= 0.1:
            t = (0.11 - start_depth) / (end_depth - start_depth)
            clipped = tuple(start[i] + t * (end[i] - start[i]) for i in range(3))
            if start_depth <= 0.1:
                start = clipped
            else:
                end = clipped
        a, b = project(start), project(end)
        if a is not None and b is not None:
            y = (a[1] + b[1]) / 2
            fade = min(0.82, max(0.35, (y - header_end) / (size - header_end) * 0.82))
            _paint_line(pixels, size, _mix(colors["view"], color, fade), a, b, width * raster_scale, clip)

    for coordinate in range(-64, 65, 2):
        color = colors.get("grid_major", colors["grid"]) if coordinate == 0 or coordinate % 8 == 0 else colors["grid"]
        ground_line((coordinate, -80, 0), (coordinate, 80, 0), color)
        ground_line((-80, coordinate, 0), (80, coordinate, 0), color)
    icon = _mix(colors["panel"], colors["text"], 0.55)
    header_icon = _mix(colors["header"], colors["header_text"], 0.55)
    for y in (header_end + 8 * raster_scale, header_end + 17 * raster_scale,
              header_end + 26 * raster_scale, header_end + 35 * raster_scale):
        _paint_line(pixels, size, icon, (margin + 3 * raster_scale, y),
                    (margin + 8 * raster_scale, y + 3 * raster_scale), raster_scale)
    for x1, x2 in ((margin + 15 * raster_scale, margin + 24 * raster_scale),
                   (margin + 29 * raster_scale, margin + 38 * raster_scale)):
        _paint_line(pixels, size, header_icon, (x1, header_end / 2),
                    (x2, header_end / 2), raster_scale)
    for x1, x2, y in ((side_start + 4 * raster_scale, size - margin - 4 * raster_scale, header_end + 10 * raster_scale),
                      (side_start + 4 * raster_scale, size - margin - 4 * raster_scale, header_end + 22 * raster_scale),
                      (side_start + 4 * raster_scale, size - margin - 9 * raster_scale, header_end + 34 * raster_scale),
                      (side_start + 4 * raster_scale, size - margin - 4 * raster_scale, header_end + 50 * raster_scale)):
        _paint_line(pixels, size, icon, (x1, y), (x2, y), raster_scale)
    _paint_line(pixels, size, colors["selected"],
                (side_start + 4 * raster_scale, header_end + 41 * raster_scale),
                (size - margin - 4 * raster_scale, header_end + 41 * raster_scale), 2.0 * raster_scale)
    _paint_line(pixels, size, colors["active"],
                (side_start + 4 * raster_scale, header_end + 50 * raster_scale),
                (size - margin - 4 * raster_scale, header_end + 50 * raster_scale), 2.0 * raster_scale)
    for x1, x2 in ((center_x + 10 * raster_scale, center_x + 16 * raster_scale),
                   (center_x + 20 * raster_scale, center_x + 28 * raster_scale),
                   (center_x + 32 * raster_scale, center_x + 37 * raster_scale)):
        _paint_line(pixels, size, colors["status_text"],
                    (x1, status_top + 4 * raster_scale), (x2, status_top + 4 * raster_scale),
                    0.8 * raster_scale,
                    (int(tool_end + raster_scale), status_top, int(side_start), size - margin))
    vertices = [project((x, y, z)) for z in (0, 2) for y in (-1, 1) for x in (-1, 1)]
    faces = ((4, 5, 7, 6), (0, 1, 5, 4), (1, 3, 7, 5))
    for face, shade in zip(faces, (0.72, 0.48, 0.60)):
        points = tuple(vertices[index] for index in face)
        if all(point is not None for point in points):
            _fill_polygon(pixels, size, (shade, shade, shade), points, clip)
    for start, end in ((0, 1), (1, 3), (3, 7), (7, 6), (6, 4), (4, 0)):
        if vertices[start] is not None and vertices[end] is not None:
            _paint_line(pixels, size, colors["active"], vertices[start], vertices[end],
                        1.25 * raster_scale, clip)
    assert len(pixels) == size * size * 4
    return [channel for y in range(size - 1, -1, -1) for channel in pixels[y * size * 4:(y + 1) * size * 4]]


MANAGER_PREVIEW_SIZE = (352, 198)
MANAGER_PALETTE_ROLES = ("view", "panel", "selection", "text", "active")
MANAGER_PREVIEW_ROLES = (
    "view", "view_high", "background_type", "manager_header",
    "manager_view_header", "manager_panel", "active", "grid",
    "manager_outliner", "outliner_text", "manager_outliner_selected",
    "manager_outliner_header", "widget_inner", "widget_selected",
    "field_inner", "field_selected", "field_text", "timeline",
    "timeline_header", "playhead", "keyframe", "keyframe_selected",
    "roundness", "field_roundness", "list_roundness",
)


class _WorkspaceCanvas:
    def __init__(self, width, height):
        self.width, self.height = width, height
        self.scale = width / 176
        self.pixels = [0.0, 0.0, 0.0, 1.0] * (width * height)
        self.clip = (0, 0, width, height)

    def pixel(self, x, y, color):
        left, top, right, bottom = self.clip
        if left <= x < right and top <= y < bottom:
            i = ((self.height - 1 - y) * self.width + x) * 4
            self.pixels[i:i + 4] = (*color[:3], 1.0)

    def rect(self, x0, y0, x1, y1, color):
        s = self.scale
        left, top, right, bottom = self.clip
        xa, xb = max(left, round(x0*s)), min(right, round(x1*s))
        ya, yb = max(top, round(y0*s)), min(bottom, round(y1*s))
        if xb <= xa:
            return
        row = [*color[:3], 1.0] * (xb-xa)
        for y in range(ya, yb):
            i = ((self.height-1-y)*self.width+xa)*4
            self.pixels[i:i+len(row)] = row

    def round_rect(self, x0, y0, x1, y1, color, factor):
        s = self.scale
        r = min(max(0.0, factor)*(y1-y0), (x1-x0)/2, (y1-y0)/2)*s
        if r <= 0:
            self.rect(x0, y0, x1, y1, color)
            return
        xa, ya, xb, yb = round(x0*s), round(y0*s), round(x1*s), round(y1*s)
        for y in range(ya, yb):
            for x in range(xa, xb):
                cx = min(max(x+.5, xa+r), xb-r)
                cy = min(max(y+.5, ya+r), yb-r)
                if (x+.5-cx)**2 + (y+.5-cy)**2 <= r*r:
                    self.pixel(x, y, color)

    def line(self, x0, y0, x1, y1, color, width=1):
        s = self.scale
        steps = max(1, int(max(abs(x1-x0), abs(y1-y0))*s*2))
        n = max(1, round(width*s))
        for j in range(steps+1):
            t = j/steps
            x = round((x0+(x1-x0)*t)*s)-n//2
            y = round((y0+(y1-y0)*t)*s)-n//2
            for dy in range(n):
                for dx in range(n):
                    self.pixel(x+dx, y+dy, color)

    def polygon(self, points, color, shade=1.0):
        s = self.scale
        pts = [(x*s, y*s) for x, y in points]
        for y in range(max(0, int(min(p[1] for p in pts))),
                       min(self.height, int(max(p[1] for p in pts))+1)):
            xs, scan = [], y+.5
            for (x0, y0), (x1, y1) in zip(pts, pts[1:]+pts[:1]):
                if (y0 <= scan < y1) or (y1 <= scan < y0):
                    xs.append(x0+(scan-y0)*(x1-x0)/(y1-y0))
            xs.sort()
            for left, right in zip(xs[::2], xs[1::2]):
                c = tuple(channel*shade for channel in color)
                for x in range(max(0, round(left)), min(self.width, round(right))):
                    self.pixel(x, y, c)

    def circle(self, cx, cy, radius, color):
        s, r = self.scale, radius*self.scale
        for y in range(max(0, int((cy-radius)*s)), min(self.height, int((cy+radius)*s)+1)):
            for x in range(max(0, int((cx-radius)*s)), min(self.width, int((cx+radius)*s)+1)):
                if (x+.5-cx*s)**2+(y+.5-cy*s)**2 <= r*r:
                    self.pixel(x, y, color)


def _gradient_mix(first, second, factor):
    if factor <= 0:
        return tuple(first)
    if factor >= 1:
        return tuple(second)
    return tuple((a**(1/2.2)*(1-factor)+b**(1/2.2)*factor)**2.2
                 for a, b in zip(first, second))


def manager_view_background(colors, screen_u, screen_v):
    mode = colors["background_type"]
    if mode == "SINGLE_COLOR":
        return tuple(colors["view_high"])
    if mode == "RADIAL":
        amount = min(1.0, math.hypot(screen_u - .5, screen_v - .5) * math.sqrt(2))
        return _gradient_mix(colors["view_high"], colors["view"], amount)
    if mode == "LINEAR":
        return _gradient_mix(colors["view"], colors["view_high"],
                             max(0.0, min(1.0, screen_v)))
    raise ValueError(f"Unsupported view background type: {mode}")


def render_manager_preview(colors, size=MANAGER_PREVIEW_SIZE):
    """Render the shared 176:99 theme composition used by the floating manager."""
    width, height = size
    if width <= 0 or height <= 0 or abs(width/height-16/9) > 1e-6:
        raise ValueError("Manager preview dimensions must use 16:9 aspect ratio")
    if any(colors.get(role) is None for role in MANAGER_PREVIEW_ROLES):
        return None
    mode = colors["background_type"]
    if mode not in {"SINGLE_COLOR", "LINEAR", "RADIAL"}:
        return None
    c = _WorkspaceCanvas(width, height)
    r, rr, line, poly = c.rect, c.round_rect, c.line, c.polygon
    R = colors["roundness"]
    RF = colors["field_roundness"]
    r(0, 0, 176, 99, colors["manager_outliner"])
    r(0, 0, 176, 8, colors["manager_header"])
    for x in (4, 22, 40):
        rr(x, 2, x+14, 6,
           colors["widget_selected"] if x == 4 else colors["widget_inner"], R)
    rr(150, 2, 172, 6, colors["widget_inner"], R)
    if mode == "SINGLE_COLOR":
        r(0, 8, 109, 79, colors["view_high"])
    else:
        s = c.scale
        for py in range(round(8*s), round(79*s)):
            y = py/s+.5/s
            for px in range(round(109*s)):
                x = px/s+.5/s
                if mode == "RADIAL":
                    u, v = x/109, (y-8)/71
                    col = manager_view_background(colors, u, v)
                else:
                    col = manager_view_background(colors, x/109, (79-y)/71)
                c.pixel(px, py, col)
    c.clip = (0, round(15*c.scale), round(109*c.scale), round(79*c.scale))
    vx, hy = 54.5, 34
    for k in range(-1, 7):
        line(0, hy+27/(1+k*.35), 109, hy+27/(1+k*.35), colors["grid"], .6)
    for j in range(-4, 5):
        line(vx, hy, vx+j*20*45/27, 79, colors["grid"], .6)
    if colors.get("axis_x") is not None:
        line(0, 61, 109, 61, colors["axis_x"], .9)
    if colors.get("axis_y") is not None:
        line(vx, hy, vx, 79, colors["axis_y"], .9)
    c.clip = (0, 0, width, height)
    top = [(54,38),(68,45),(54,52),(40,45)]
    left = [(40,45),(54,52),(54,68),(40,61)]
    right = [(54,52),(68,45),(68,61),(54,68)]
    for face, shade in ((top,.72),(left,.48),(right,.60)):
        poly(face, (.62,.64,.67), shade)
    hexa = [(54,38),(68,45),(68,61),(54,68),(40,61),(40,45)]
    for p, q in zip(hexa, hexa[1:]+hexa[:1]):
        line(*p, *q, colors["active"], 1.3)
    r(0, 8, 109, 15, colors["manager_view_header"])
    for x, w in ((4,16),(24,12),(40,12),(88,16)):
        rr(x,10,x+w,13,colors["widget_inner"],R)
    r(109,8,176,15,colors["manager_outliner_header"])
    rr(111,25,174,33,colors["manager_outliner_selected"],colors["list_roundness"])
    for i, (w, selected) in enumerate(((30,0),(24,1),(34,0),(20,0))):
        y=21+i*8
        c.circle(116,y,1.8,colors["active"] if selected else colors["outliner_text"])
        r(122,y-1.5,122+w,y+1.5,colors["outliner_text"])
    r(109,50,176,99,colors["manager_panel"])
    r(109,50,119,99,colors["manager_outliner"])
    for i, y in enumerate((54,62,70,78)):
        rr(112,y,116,y+4,colors["active"] if i==0 else colors["widget_inner"],R)
    for y, fill in ((54,28),(63,14),(72,0),(81,0)):
        rr(123,y,170,y+6,colors["field_inner"],RF)
        if fill:
            rr(123,y,123+fill,y+6,colors["field_selected"],RF)
    r(123,90,143,94,colors["field_text"])
    r(0,79,109,99,colors["timeline"])
    r(0,79,109,85,colors["timeline_header"])
    for x in range(6,106,9):
        line(x,80,x,83,colors["field_text"],.6)
    line(24,92,87,92,colors["widget_inner"],.6)
    for x in (24,60,87):
        c.circle(x,92,2.2,colors["keyframe_selected"] if x==60 else colors["keyframe"])
    line(45,79,45,99,colors["playhead"],1)
    c.circle(45,80.5,1.5,colors["playhead"])
    return c.pixels


def manager_preview_available(colors):
    return (all(colors.get(role) is not None for role in MANAGER_PREVIEW_ROLES)
            and all(0 <= colors[key] <= 1 for key in (
                "roundness", "field_roundness", "list_roundness")))


def _preview_available(colors):
    required = {"view", "view_high", "background_type", "header", "header_text", "statusbar", "status_text", "panel", "text", "active", "selected", "grid"}
    return required <= colors.keys() and all(colors[role] is not None for role in required)


theme_colors = _theme_colors
render_preview = _mockup_pixels
preview_available = _preview_available
