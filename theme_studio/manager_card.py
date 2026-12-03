"""Isolated reference card geometry and Blender GPU/BLF painter."""

from dataclasses import dataclass, replace
from pathlib import Path
import colorsys


REFERENCE_SIZE = (169.0, 190.0)
THEME_PREVIEW_SIZE = (169.0, 67.0 + 169.0 * 9 / 16)
_COMPACT_THEME_PREVIEW_SIZE = (169.0, 38.0 + 169.0 * 9 / 16)
_LAYERS = ("card", "tag_surfaces", "title",
           "applied_badge", "tag_text", "favorite")
_NO_CLIP = (1.0, 1.0, 0.0, 0.0)


@dataclass(frozen=True)
class CardState:
    name: str
    tags: tuple[str, ...]
    selected: bool
    preview_texture: object = None
    use_theme_preview: bool = False
    favorite: bool = False


@dataclass(frozen=True)
class CardStyle:
    preview: tuple[float, ...]
    footer: tuple[float, ...]
    outline: tuple[float, ...]
    text: tuple[float, ...]
    pill: tuple[float, ...]
    muted_text: tuple[float, float, float]
    badge: tuple[float, float, float]
    badge_check: tuple[float, float, float]
    footer_selected: tuple[float, ...]
    text_selected: tuple[float, ...]
    favorite: tuple[float, ...]


@dataclass(frozen=True)
class TagPill:
    text: str
    bounds: tuple[float, float, float, float]
    text_origin: tuple[float, float]
    font_size: float


@dataclass(frozen=True)
class CardGeometry:
    bounds: tuple[float, float, float, float]
    footer: tuple[float, float, float, float]
    preview: tuple[float, float, float, float]
    name_rect: tuple[float, float, float, float]
    name: str
    name_origin: tuple[float, float]
    name_font_size: float
    badge_center: tuple[float, float] | None
    badge_radius: float
    corner_radius: float
    outline_width: float
    tag_radius: float
    check_bounds: tuple[float, float, float, float] | None
    tags: tuple[TagPill, ...]
    favorite_bounds: tuple[float, float, float, float]
    layers: tuple[str, ...] = _LAYERS


def reference_style():
    """Reference-dark fixture colors, authored as sRGB values in [0, 1]."""
    return CardStyle(
        preview=(43 / 255, 45 / 255, 48 / 255),
        footer=(25 / 255, 26 / 255, 31 / 255),
        outline=(244 / 255, 245 / 255, 246 / 255),
        text=(246 / 255, 247 / 255, 248 / 255),
        pill=(54 / 255, 56 / 255, 60 / 255),
        muted_text=(242 / 255, 243 / 255, 244 / 255),
        badge=(246 / 255, 247 / 255, 248 / 255),
        badge_check=(45 / 255, 48 / 255, 52 / 255),
        footer_selected=(54 / 255, 56 / 255, 60 / 255),
        text_selected=(246 / 255, 247 / 255, 248 / 255),
        favorite=(246 / 255, 247 / 255, 248 / 255))


def theme_color_roles(context):
    """Read Blender 5.2 theme colors, retaining each RNA RGBA alpha."""
    theme = context.preferences.themes[0]
    space, sidebars = theme.file_browser.space, theme.regions.sidebars
    ui = theme.user_interface

    def color(owner, name):
        value = tuple(getattr(owner, name))
        if len(value) not in {3, 4}:
            raise ValueError(f"Unexpected theme color shape: {name}")
        return value

    def role(widget, name):
        return color(getattr(ui, widget), name)

    def roundness(widget):
        return float(getattr(getattr(ui, widget), "roundness"))

    return {
        "surface": color(space, "back"),
        "header": color(space, "header"),
        "sidebar": color(sidebars, "back"),
        "list_inner": role("wcol_list_item", "inner"),
        "list_item": role("wcol_list_item", "item"),
        "list_selected": role("wcol_list_item", "inner_sel"),
        "list_text": role("wcol_list_item", "text"),
        "list_text_selected": role("wcol_list_item", "text_sel"),
        "list_outline": role("wcol_list_item", "outline_sel"),
        "list_outline_normal": role("wcol_list_item", "outline"),
        "regular_inner": role("wcol_regular", "inner"),
        "regular_selected": role("wcol_regular", "inner_sel"),
        "regular_text": role("wcol_regular", "text"),
        "regular_text_selected": role("wcol_regular", "text_sel"),
        "regular_outline": role("wcol_regular", "outline"),
        "regular_outline_selected": role("wcol_regular", "outline_sel"),
        "tool_inner": role("wcol_tool", "inner"),
        "tool_selected": role("wcol_tool", "inner_sel"),
        "tool_text": role("wcol_tool", "text"),
        "tool_text_selected": role("wcol_tool", "text_sel"),
        "toggle_inner": role("wcol_toggle", "inner"),
        "toggle_selected": role("wcol_toggle", "inner_sel"),
        "toggle_text": role("wcol_toggle", "text"),
        "toggle_text_selected": role("wcol_toggle", "text_sel"),
        "toggle_outline": role("wcol_toggle", "outline"),
        "toggle_outline_selected": role("wcol_toggle", "outline_sel"),
        "popover_inner": role("wcol_menu", "inner"),
        "popover_selected": role("wcol_menu", "inner_sel"),
        "popover_text": role("wcol_menu", "text"),
        "popover_text_selected": role("wcol_menu", "text_sel"),
        "popover_outline": role("wcol_menu", "outline"),
        "popover_outline_selected": role("wcol_menu", "outline_sel"),
        "field_inner": role("wcol_text", "inner"),
        "field_selected": role("wcol_text", "inner_sel"),
        "field_text": role("wcol_text", "text"),
        "field_text_selected": role("wcol_text", "text_sel"),
        "field_outline": role("wcol_text", "outline"),
        "field_outline_selected": role("wcol_text", "outline_sel"),
        "menu_inner": role("wcol_menu_back", "inner"),
        "menu_selected": role("wcol_menu_back", "inner_sel"),
        "menu_text": role("wcol_menu_back", "text"),
        "menu_text_selected": role("wcol_menu_back", "text_sel"),
        "menu_outline": role("wcol_menu_back", "outline"),
        "menu_outline_selected": role("wcol_menu_back", "outline_sel"),
        "menu_row_inner": role("wcol_menu_item", "inner"),
        "menu_row_selected": role("wcol_menu_item", "inner_sel"),
        "menu_row_text": role("wcol_menu_item", "text"),
        "menu_row_text_selected": role("wcol_menu_item", "text_sel"),
        "menu_row_outline": role("wcol_menu_item", "outline"),
        "menu_row_outline_selected": role("wcol_menu_item", "outline_sel"),
        "regular_roundness": roundness("wcol_regular"),
        "tool_roundness": roundness("wcol_tool"),
        "toggle_roundness": roundness("wcol_toggle"),
        "popover_roundness": roundness("wcol_menu"),
        "field_roundness": roundness("wcol_text"),
        "list_roundness": roundness("wcol_list_item"),
        "menu_roundness": roundness("wcol_menu_back"),
        "menu_row_roundness": roundness("wcol_menu_item"),
    }


def widget_radius(colors, role, height):
    factor = colors.get(f"{role}_roundness")
    if factor is None:
        return 0.0
    unit = max(0.0, height) if role in {"list", "menu_row"} else min(
        max(0.0, height), 20.0)
    return max(0.0, float(factor)) * unit


def widget_radius_for(card, role, height):
    radius = getattr(card, "widget_radius", None)
    return radius(role, height) if callable(radius) else 0.0


def _ui_premultiplied_rgba(color):
    alpha = color[3] if len(color) > 3 else 1.0
    return (*(channel * alpha for channel in _linear(color[:3])), alpha)


def _text_rgba(color):
    return (*color[:3], color[3] if len(color) > 3 else 1.0)


def native_hover_colors(inner, text, outline, outline_selected=None):
    """Match Blender 5.2 interface_widgets.cc widget_active_color()."""
    gray = lambda color: (
        .2126 * color[0] + .7152 * color[1] + .0722 * color[2])
    dark = gray(text) > gray(inner)

    def adjust(color, lightness_factor):
        hue, lightness, saturation = colorsys.rgb_to_hls(*color[:3])
        rgb = colorsys.hls_to_rgb(
            hue, min(1.0, lightness * lightness_factor),
            min(1.0, saturation * 1.15))
        return (*rgb, *_text_rgba(color)[3:])

    outline_selected = outline if outline_selected is None else outline_selected
    outline_color = tuple(
        (a + b) / 2
        for a, b in zip(_text_rgba(outline), _text_rgba(outline_selected)))
    return (
        adjust(inner, 1.2 if dark else 1.1),
        adjust(text, 1.25 if dark else .8),
        outline_color,
        adjust(outline_selected, 1.15))


def _fit_text(value, width, font_size, measure, role):
    if measure(value, font_size, role)[0] <= width + 1e-6:
        return value
    suffix = "…"
    if measure(suffix, font_size, role)[0] > width + 1e-6:
        return ""
    while value and measure(value + suffix, font_size, role)[0] > width + 1e-6:
        value = value[:-1]
    return value + suffix


def layout_card(available, ui_scale, state, measure,
                corner_radius=None, tag_radius=None):
    x, y, available_w, available_h = available
    has_tags = bool(state.tags)
    reference_size = (
        ((169.0, 67.0 + 169.0 * 9 / 16) if has_tags
         else _COMPACT_THEME_PREVIEW_SIZE)
        if state.use_theme_preview else REFERENCE_SIZE)
    scale = min(ui_scale, available_w / reference_size[0],
                available_h / reference_size[1])
    width, height = reference_size[0] * scale, reference_size[1] * scale
    x += (available_w - width) / 2
    y += (available_h - height) / 2
    footer_h = (67 if has_tags or not state.use_theme_preview else 38) * scale
    footer = (0.0, 0.0, width, footer_h)
    if state.use_theme_preview:
        preview = (0.0, footer_h, width, height - footer_h)
    else:
        artwork_padding = 10 * scale
        artwork_size = min(
            max(0.0, width - 2 * artwork_padding),
            max(0.0, height - footer_h - 2 * artwork_padding))
        preview = (
            (width - artwork_size) / 2,
            footer_h + (height - footer_h - artwork_size) / 2,
            artwork_size, artwork_size)

    title_size = 15 * scale
    badge_r = 7.5 * scale
    corner_radius = 14 * scale if corner_radius is None else corner_radius
    outline_width = 1.4 * scale if state.selected else 0.0
    tag_radius = 10 * scale if tag_radius is None else tag_radius
    title_left = 18 * scale
    title_right = width - 20 * scale - 2 * badge_r - 5 * scale
    title_width = max(0.0, title_right - title_left)
    name = _fit_text(state.name, title_width, title_size, measure, "title")
    name_width = measure(name, title_size, "title")[0]
    name_y = (41 if has_tags or not state.use_theme_preview else 9) * scale
    name_rect = (title_left, name_y, title_width, 19 * scale)
    name_origin = (title_left, name_y + 2 * scale)
    badge = None
    check_bounds = None

    tag_size, pill_h = 11.5 * scale, 20 * scale
    tag_y, tag_x = 14 * scale, 18 * scale
    right_limit = width - 25 * scale
    pills = []
    for tag in state.tags[:2]:
        available_w = max(0.0, right_limit - tag_x)
        pill_w = min(available_w, measure(tag, tag_size, "tag")[0] + 16 * scale)
        fitted = _fit_text(tag, max(0.0, pill_w - 16 * scale),
                           tag_size, measure, "tag")
        if not fitted:
            break
        pills.append(TagPill(
            fitted, (tag_x, tag_y, pill_w, pill_h),
            (tag_x + 8 * scale, tag_y + (pill_h - tag_size) / 2),
            tag_size))
        tag_x += pill_w + 7 * scale

    center = (width * .86 + 4 * scale, height * .87 + 4 * scale)
    favorite_size = 22 * scale
    favorite_bounds = (
        center[0] - favorite_size / 2,
        center[1] - favorite_size / 2,
        favorite_size, favorite_size)
    return CardGeometry(
        (x, y, width, height), footer, preview,
        name_rect, name, name_origin,
        title_size, badge, badge_r, corner_radius, outline_width, tag_radius,
        check_bounds, tuple(pills), favorite_bounds)


def _linear(color):
    return tuple(channel / 12.92 if channel <= .04045 else
                  ((channel + .055) / 1.055) ** 2.4 for channel in color)


def _bounded_radius(size, radius):
    return min(max(0.0, radius), max(0.0, min(size) / 2))


def _linear_rgba_pixels(pixels):
    converted = []
    for index in range(0, len(pixels), 4):
        converted.extend((*_linear(pixels[index:index + 3]), pixels[index + 3]))
    return converted


def _matrix(gpu):
    return gpu.matrix.get_projection_matrix() @ gpu.matrix.get_model_view_matrix()


def _batch(batch_for_shader, shader, rect, tex_coords=None):
    x, y, width, height = rect
    if tex_coords is None:
        tex_coords = ((0, 0), (1, 0), (1, 1), (0, 1))
    return batch_for_shader(shader, "TRI_FAN", {
        "pos": ((x, y), (x + width, y),
                (x + width, y + height), (x, y + height)),
        "texCoord": tex_coords})


def _at_origin(rect, origin):
    return rect[0] + origin[0], rect[1] + origin[1], rect[2], rect[3]


def _round_shader(gpu):
    info = gpu.types.GPUShaderCreateInfo()
    info.push_constant("MAT4", "ModelViewProjectionMatrix")
    info.push_constant("VEC2", "size")
    info.push_constant("FLOAT", "radius")
    info.push_constant("FLOAT", "footer_height")
    info.push_constant("FLOAT", "outline_width")
    info.push_constant("VEC4", "preview_color")
    info.push_constant("VEC4", "footer_color")
    info.push_constant("VEC4", "outline_color")
    info.push_constant("VEC4", "clip_rect")
    info.vertex_in(0, "VEC2", "pos")
    info.vertex_in(1, "VEC2", "texCoord")
    interface = gpu.types.GPUStageInterfaceInfo("reference_card_surface_interface")
    interface.smooth("VEC2", "uv")
    interface.smooth("VEC2", "region_position")
    info.vertex_out(interface)
    info.fragment_out(0, "VEC4", "fragColor")
    info.vertex_source(
        "void main(){ uv=texCoord; region_position=pos; "
        "gl_Position=ModelViewProjectionMatrix*vec4(pos,0.0,1.0); }")
    info.fragment_source("""
    void main() {
      if (clip_rect.z > clip_rect.x && clip_rect.w > clip_rect.y &&
          (region_position.x < clip_rect.x || region_position.x > clip_rect.z ||
           region_position.y < clip_rect.y || region_position.y > clip_rect.w)) {
        discard;
      }
      vec2 p = uv * size;
      vec2 q = abs(p - size * 0.5) - (size * 0.5 - vec2(radius));
      float d = length(max(q, vec2(0.0))) + min(max(q.x, q.y), 0.0) - radius;
      float aa = fwidth(d);
      float coverage = 1.0 - smoothstep(-aa, aa, d);
      vec4 color = p.y < footer_height ? footer_color : preview_color;
      if (outline_width > 0.0) {
        float edge = smoothstep(-outline_width - aa,
                                -outline_width + aa, d);
        color = mix(color, outline_color, edge);
      }
      fragColor = vec4(color.rgb * coverage, color.a * coverage);
    }
    """)
    return gpu.shader.create_from_info(info)


def _image_shader(gpu):
    info = gpu.types.GPUShaderCreateInfo()
    info.push_constant("MAT4", "ModelViewProjectionMatrix")
    info.push_constant("VEC4", "clip_rect")
    info.push_constant("VEC4", "card_bounds")
    info.push_constant("FLOAT", "card_radius")
    info.sampler(0, "FLOAT_2D", "image")
    info.vertex_in(0, "VEC2", "pos")
    info.vertex_in(1, "VEC2", "texCoord")
    interface = gpu.types.GPUStageInterfaceInfo("reference_card_image_interface")
    interface.smooth("VEC2", "uv")
    interface.smooth("VEC2", "region_position")
    info.vertex_out(interface)
    info.fragment_out(0, "VEC4", "fragColor")
    info.vertex_source(
        "void main(){ uv=texCoord; region_position=pos; "
        "gl_Position=ModelViewProjectionMatrix*vec4(pos,0.0,1.0); }")
    info.fragment_source("""
    void main() {
      if (clip_rect.z > clip_rect.x && clip_rect.w > clip_rect.y &&
          (region_position.x < clip_rect.x || region_position.x > clip_rect.z ||
           region_position.y < clip_rect.y || region_position.y > clip_rect.w)) {
        discard;
      }
       vec2 p = region_position - card_bounds.xy;
       vec2 half_size = card_bounds.zw * 0.5;
       vec2 q = abs(p - half_size) - (half_size - vec2(card_radius));
       float d = length(max(q, vec2(0.0))) + min(max(q.x, q.y), 0.0) - card_radius;
       float aa = fwidth(d);
       float coverage = 1.0 - smoothstep(-aa, aa, d);
       vec4 color = texture(image, uv);
       fragColor = vec4(color.rgb * color.a * coverage,
                        color.a * coverage);
    }
    """)
    return gpu.shader.create_from_info(info)


def _icon_shader(gpu):
    info = gpu.types.GPUShaderCreateInfo()
    info.push_constant("MAT4", "ModelViewProjectionMatrix")
    info.push_constant("VEC4", "color")
    info.push_constant("VEC4", "clip_rect")
    info.sampler(0, "FLOAT_2D", "image")
    info.vertex_in(0, "VEC2", "pos")
    info.vertex_in(1, "VEC2", "texCoord")
    interface = gpu.types.GPUStageInterfaceInfo("manager_icon_interface")
    interface.smooth("VEC2", "uv")
    interface.smooth("VEC2", "region_position")
    info.vertex_out(interface)
    info.fragment_out(0, "VEC4", "fragColor")
    info.vertex_source(
        "void main(){ uv=texCoord; region_position=pos; "
        "gl_Position=ModelViewProjectionMatrix*vec4(pos,0.0,1.0); }")
    info.fragment_source("""
    void main() {
      if (clip_rect.z > clip_rect.x && clip_rect.w > clip_rect.y &&
          (region_position.x < clip_rect.x || region_position.x > clip_rect.z ||
           region_position.y < clip_rect.y || region_position.y > clip_rect.w)) {
        discard;
      }
      float coverage = texture(image, uv).a;
      fragColor = vec4(color.rgb * coverage, color.a * coverage);
    }
    """)
    return gpu.shader.create_from_info(info)


class ReferenceCard:
    def __init__(self, bpy, gpu, blf, batch_for_shader, ui_scale,
                 surface_shader, image_shader, line_shader,
                 icon_images=None, icon_textures=None, icon_shader=None):
        self.bpy, self.gpu, self.blf = bpy, gpu, blf
        self.batch_for_shader = batch_for_shader
        self.ui_scale = ui_scale
        self.title_font_id = 0
        self.tag_font_id = 0
        self.icon_images = {} if icon_images is None else dict(icon_images)
        self.icon_textures = {} if icon_textures is None else dict(icon_textures)
        self.icon_shader = icon_shader
        self.preview_textures = {}
        self.surface_shader, self.image_shader = surface_shader, image_shader
        self.line_shader = line_shader
        self.style = reference_style()
        self.theme_colors = {}
        self.state = CardState("Blender Dark", ("blender", "dark"), True)
        self.closed = False

    def refresh_theme(self, context):
        colors = theme_color_roles(context)
        self.theme_colors.clear()
        self.theme_colors.update(colors)
        self.style = replace(
            self.style,
            preview=colors["list_inner"],
            footer=colors["list_inner"],
            text=colors["list_text"],
            outline=colors["list_outline"],
            pill=colors["menu_row_inner"],
            muted_text=colors["menu_row_text"],
            badge=colors["list_selected"][:3],
            badge_check=colors["list_text_selected"][:3],
            footer_selected=colors["list_selected"],
            text_selected=colors["list_text_selected"],
            favorite=colors["regular_text"])
        return self.theme_colors

    def widget_radius(self, role, height):
        if role in {"list", "menu_row"}:
            return widget_radius(self.theme_colors, role, height)
        return widget_radius(
            self.theme_colors, role, min(max(0.0, height), 20 * self.ui_scale))

    def draw(self, content_rect, state=None, clip_rect=None):
        if self.closed:
            return
        state = self.state if state is None else state
        measure = lambda text, size, role: self._measure(text, size, role)
        card_scale = min(
            self.ui_scale, content_rect[2] / REFERENCE_SIZE[0],
            content_rect[3] / REFERENCE_SIZE[1])
        geometry = layout_card(
            content_rect, self.ui_scale, state, measure,
            self.widget_radius("list", 20 * card_scale),
            self.widget_radius("regular", 20 * card_scale))
        draw_card(geometry, state, self.style, self, self.gpu,
                  self.blf, self.batch_for_shader, clip_rect)

    def _measure(self, text, size, role):
        font_id = self.title_font_id if role == "title" else self.tag_font_id
        self.blf.size(font_id, max(1, round(size)))
        return self.blf.dimensions(font_id, text)

    def measure_details_text(self, text, size, role="tag"):
        return self._measure(text, size, role)

    native_hover_colors = staticmethod(native_hover_colors)

    def draw_details_fill(self, rect, color, radius, clip_rect=None):
        previous_blend = self.gpu.state.blend_get()
        try:
            self.gpu.state.blend_set("ALPHA_PREMULT")
            _draw_rounded(
                self, self.gpu, self.batch_for_shader, rect, radius,
                _ui_premultiplied_rgba(color), clip_rect)
        finally:
            self.gpu.state.blend_set(previous_blend)

    def draw_details_text(self, text, position, size, color, role="tag",
                          max_width=None, center_y=None, center_x=None):
        font_id = self.title_font_id if role == "title" else self.tag_font_id
        if max_width is not None:
            text = _fit_text(
                text, max_width, size, self._measure, role)
        if center_x is not None or center_y is not None:
            text_width, text_height = self._measure(text, size, role)
            position = (
                center_x - text_width / 2 if center_x is not None else position[0],
                center_y - text_height / 2 if center_y is not None else position[1])
        _draw_text(
            self.blf, self.gpu, font_id, size, color, position, text)
        return self._measure(text, size, role)

    def draw_details_lines(self, points, color, width):
        _draw_lines(self, self.gpu, self.batch_for_shader, points, color, width)

    def draw_details_icon(self, name, bounds, color):
        _draw_icon(
            self, self.gpu, self.batch_for_shader, name, bounds, color)

    def close(self):
        if self.closed:
            return
        self.closed = True
        icon_images = tuple(self.icon_images.values())
        icon_textures = self.icon_textures
        self.surface_shader = self.image_shader = None
        self.line_shader = None
        self.icon_images = {}
        self.icon_textures = {}
        self.icon_shader = None
        for icon_image in icon_images:
            try:
                self.bpy.data.images.remove(icon_image)
            except (ReferenceError, RuntimeError, ValueError):
                pass
        icon_textures.clear()
        self.preview_textures.clear()

    def prepare_previews(self, records):
        """Create theme preview textures once, while the manager has GPU context."""
        for record in records:
            pixels = record.get("pixels")
            if not pixels:
                continue
            key = record.get("signature") or record["filepath"]
            if key in self.preview_textures:
                continue
            dimensions = record.get(
                "preview_dimensions",
                (record.get("preview_size", 128), record.get("preview_size", 128)))
            # RGBA32F sampler is raw; convert sRGB preview RGB once at upload.
            upload_pixels = _linear_rgba_pixels(pixels)
            data = self.gpu.types.Buffer(
                "FLOAT", (len(upload_pixels),), upload_pixels)
            texture = self.gpu.types.GPUTexture(
                dimensions, format="RGBA32F", data=data)
            texture.filter_mode(True)
            self.preview_textures[key] = texture

    def retain_previews(self, records):
        keys = {
            record.get("signature") or record["filepath"]
            for record in records
            if record.get("pixels")}
        for key in tuple(self.preview_textures):
            if key not in keys:
                self.preview_textures.pop(key, None)

    def state_for(self, record, selected=False):
        key = record.get("signature") or record["filepath"]
        return CardState(
            record["name"], (), selected,
            self.preview_textures.get(key), True)

    def draw_theme_preview(self, record, bounds, clip_rect=None):
        if self.closed:
            return False
        texture = self.state_for(record).preview_texture
        if texture is None:
            return False
        previous_blend = self.gpu.state.blend_get()
        try:
            self.gpu.state.blend_set("ALPHA_PREMULT")
            shader = self.image_shader
            shader.bind()
            _set_clip(shader, clip_rect)
            shader.uniform_float("ModelViewProjectionMatrix", _matrix(self.gpu))
            shader.uniform_float("card_bounds", bounds)
            shader.uniform_float("card_radius", 0.0)
            shader.uniform_sampler("image", texture)
            _batch(self.batch_for_shader, shader, bounds).draw(shader)
        finally:
            self.gpu.state.blend_set(previous_blend)
        return True

    def favorite_bounds(self, available, state):
        geometry = layout_card(available, self.ui_scale, state, self._measure)
        x, y = geometry.bounds[:2]
        left, bottom, width, height = geometry.favorite_bounds
        return x + left, y + bottom, width, height


def draw_card(geometry, state, style, resources, gpu, blf, batch_for_shader,
              clip_rect=None):
    """Paint one card from explicit geometry, visual state and owned resources."""
    if resources.closed:
        return
    origin = geometry.bounds[:2]
    card_radius = _bounded_radius(geometry.bounds[2:], geometry.corner_radius)
    previous_blend = gpu.state.blend_get()
    try:
        gpu.state.blend_set("ALPHA_PREMULT")
        shader = resources.surface_shader
        shader.bind()
        _set_clip(shader, clip_rect)
        shader.uniform_float("ModelViewProjectionMatrix", _matrix(gpu))
        shader.uniform_float("size", geometry.bounds[2:])
        shader.uniform_float("radius", card_radius)
        shader.uniform_float("footer_height", geometry.footer[3])
        shader.uniform_float("outline_width", geometry.outline_width)
        shader.uniform_float(
            "preview_color", _ui_premultiplied_rgba(style.preview))
        footer_color = style.footer_selected if state.selected else style.footer
        title_color = style.text_selected if state.selected else style.text
        shader.uniform_float(
            "footer_color", _ui_premultiplied_rgba(footer_color))
        shader.uniform_float(
            "outline_color", _ui_premultiplied_rgba(style.outline))
        batch = _batch(batch_for_shader, shader, geometry.bounds)
        batch.draw(shader)

        texture = state.preview_texture if state.use_theme_preview else None
        if texture is not None:
            image_shader = resources.image_shader
            image_shader.bind()
            _set_clip(image_shader, clip_rect)
            image_shader.uniform_float(
                "ModelViewProjectionMatrix", _matrix(gpu))
            image_shader.uniform_float("card_bounds", geometry.bounds)
            image_shader.uniform_float("card_radius", card_radius)
            image_shader.uniform_sampler("image", texture)
            _batch(batch_for_shader, image_shader,
                   _at_origin(geometry.preview, origin)).draw(image_shader)

        # Draw selection stroke after full-bleed art so image cannot hide it.
        if geometry.outline_width > 0:
            shader.bind()
            _set_clip(shader, clip_rect)
            shader.uniform_float("ModelViewProjectionMatrix", _matrix(gpu))
            shader.uniform_float("size", geometry.bounds[2:])
            shader.uniform_float("radius", card_radius)
            shader.uniform_float("footer_height", geometry.footer[3])
            shader.uniform_float("outline_width", geometry.outline_width)
            shader.uniform_float("preview_color", (0.0, 0.0, 0.0, 0.0))
            shader.uniform_float("footer_color", (0.0, 0.0, 0.0, 0.0))
            shader.uniform_float(
                "outline_color", _ui_premultiplied_rgba(style.outline))
            _batch(batch_for_shader, shader, geometry.bounds).draw(shader)

        for pill in geometry.tags:
            _draw_rounded(
                resources, gpu, batch_for_shader,
                _at_origin(pill.bounds, origin),
                geometry.tag_radius,
                _ui_premultiplied_rgba(style.pill), clip_rect)

        title_font_id = resources.title_font_id
        _draw_text(
            blf, gpu, title_font_id, geometry.name_font_size, title_color,
            (geometry.name_origin[0] + origin[0],
             geometry.name_origin[1] + origin[1]), geometry.name, clip_rect)
        if geometry.badge_center is not None:
            cx = geometry.badge_center[0] + origin[0]
            cy = geometry.badge_center[1] + origin[1]
            radius = geometry.badge_radius
            _draw_rounded(
                resources, gpu, batch_for_shader,
                (cx - radius, cy - radius, 2 * radius, 2 * radius),
                geometry.badge_radius, _ui_premultiplied_rgba(style.badge), clip_rect)
            _draw_icon(
                resources, gpu, batch_for_shader, "check",
                _at_origin(geometry.check_bounds, origin),
                style.badge_check, clip_rect)
        for pill in geometry.tags:
            tag_font_id = resources.tag_font_id
            _draw_text(
                blf, gpu, tag_font_id, pill.font_size, style.muted_text,
                (pill.text_origin[0] + origin[0],
                 pill.text_origin[1] + origin[1]), pill.text, clip_rect)
        _draw_icon(
            resources, gpu, batch_for_shader,
            "star-filled" if state.favorite else "star",
            _at_origin(geometry.favorite_bounds, origin),
            (style.favorite if state.favorite else
             style.outline if not state.use_theme_preview
             else tuple((outline + preview) / 2
                        for outline, preview in
                        zip(style.outline, style.preview))), clip_rect)
    finally:
        gpu.state.blend_set(previous_blend)


def _set_clip(shader, clip_rect):
    if clip_rect is None:
        value = _NO_CLIP
    else:
        x, y, width, height = clip_rect
        value = (x, y, x + width, y + height)
    shader.uniform_float("clip_rect", value)


def _draw_rounded(resources, gpu, batch_for_shader, rect, radius, color,
                  clip_rect=None):
    shader = resources.surface_shader
    shader.bind()
    _set_clip(shader, clip_rect)
    shader.uniform_float("ModelViewProjectionMatrix", _matrix(gpu))
    shader.uniform_float("size", rect[2:])
    shader.uniform_float("radius", _bounded_radius(rect[2:], radius))
    shader.uniform_float("footer_height", 0.0)
    shader.uniform_float("outline_width", 0.0)
    shader.uniform_float("preview_color", color)
    shader.uniform_float("footer_color", color)
    shader.uniform_float("outline_color", color)
    x, y, width, height = rect
    # Keep SDF antialiasing outside quad; UVs preserve original shape bounds.
    pad = 1.0
    _batch(
        batch_for_shader, shader,
        (x - pad, y - pad, width + 2 * pad, height + 2 * pad),
        ((-pad / width, -pad / height),
         (1 + pad / width, -pad / height),
         (1 + pad / width, 1 + pad / height),
         (-pad / width, 1 + pad / height))).draw(shader)


def _draw_text(blf, gpu, font_id, size, color, position, text, clip_rect=None):
    previous_blend = gpu.state.blend_get()
    clipping = clip_rect is not None
    try:
        if clipping:
            x, y, width, height = clip_rect
            blf.clipping(font_id, x, y, x + width, y + height)
            blf.enable(font_id, blf.CLIPPING)
        blf.size(font_id, max(1, round(size)))
        blf.color(font_id, *_text_rgba(color))
        blf.position(font_id, *position, 0)
        blf.draw(font_id, text)
    finally:
        try:
            if clipping:
                blf.disable(font_id, blf.CLIPPING)
        finally:
            gpu.state.blend_set(previous_blend)


def _line_quad(start, end, width):
    margin = width / 2 + 1.0
    x0 = min(start[0], end[0]) - margin
    y0 = min(start[1], end[1]) - margin
    x1 = max(start[0], end[0]) + margin
    y1 = max(start[1], end[1]) + margin
    return ((x0, y0), (x1, y0), (x1, y1),
            (x0, y0), (x1, y1), (x0, y1))


def _line_shader(gpu):
    info = gpu.types.GPUShaderCreateInfo()
    info.push_constant("MAT4", "ModelViewProjectionMatrix")
    info.push_constant("VEC2", "line_start")
    info.push_constant("VEC2", "line_end")
    info.push_constant("FLOAT", "line_width")
    info.push_constant("VEC4", "color")
    info.push_constant("VEC4", "clip_rect")
    info.vertex_in(0, "VEC2", "pos")
    interface = gpu.types.GPUStageInterfaceInfo("reference_card_line_interface")
    interface.smooth("VEC2", "region_position")
    info.vertex_out(interface)
    info.fragment_out(0, "VEC4", "fragColor")
    info.vertex_source("""
    void main() {
      region_position = pos;
      gl_Position = ModelViewProjectionMatrix * vec4(pos, 0.0, 1.0);
    }
    """)
    info.fragment_source("""
    void main() {
      if (clip_rect.z >= clip_rect.x && clip_rect.w >= clip_rect.y &&
          (region_position.x < clip_rect.x || region_position.x > clip_rect.z ||
           region_position.y < clip_rect.y || region_position.y > clip_rect.w)) {
        discard;
      }
      vec2 segment = line_end - line_start;
      float denominator = max(dot(segment, segment), 1e-12);
      float t = clamp(dot(region_position - line_start, segment) / denominator,
                      0.0, 1.0);
      float distance_to_line =
          length(region_position - (line_start + t * segment));
      float distance_to_edge = distance_to_line - line_width * 0.5;
      float aa = max(fwidth(distance_to_edge), 1e-4);
      float coverage = 1.0 - smoothstep(-aa, aa, distance_to_edge);
      fragColor = vec4(color.rgb * coverage, color.a * coverage);
    }
    """)
    return gpu.shader.create_from_info(info)


def _draw_lines(resources, gpu, batch_for_shader, points, color, width,
                clip_rect=None):
    shader = resources.line_shader
    previous_blend = gpu.state.blend_get()
    try:
        gpu.state.blend_set("ALPHA_PREMULT")
        for start, end in zip(points, points[1:]):
            shader.bind()
            _set_clip(shader, clip_rect)
            shader.uniform_float("ModelViewProjectionMatrix", _matrix(gpu))
            shader.uniform_float("line_start", start)
            shader.uniform_float("line_end", end)
            shader.uniform_float("line_width", width)
            shader.uniform_float("color", _ui_premultiplied_rgba(color))
            batch_for_shader(
                shader, "TRIS", {"pos": _line_quad(start, end, width)}
            ).draw(shader)
    finally:
        gpu.state.blend_set(previous_blend)


def _draw_icon(resources, gpu, batch_for_shader, name, rect, color,
               clip_rect=None):
    shader = resources.icon_shader
    previous_blend = gpu.state.blend_get()
    try:
        gpu.state.blend_set("ALPHA_PREMULT")
        shader.bind()
        _set_clip(shader, clip_rect)
        shader.uniform_float("ModelViewProjectionMatrix", _matrix(gpu))
        shader.uniform_float("color", _ui_premultiplied_rgba(color))
        shader.uniform_sampler("image", resources.icon_textures[name])
        _batch(batch_for_shader, shader, rect).draw(shader)
    finally:
        gpu.state.blend_set(previous_blend)


def create_reference_card(context, bpy, gpu, blf, batch_for_shader):
    """Create card rendering resources at invoke time."""
    asset_dir = Path(__file__).resolve().parent / "assets"
    icon_images, icon_textures = {}, {}
    try:
        for name in (
                "star", "star-filled", "check", "chevron-left", "chevron-right",
                "chevron-down", "search", "filter", "sort", "close",
                "plus", "upload", "download", "copy", "trash", "grid",
                "clock", "tag", "folder", "settings"):
            icon_image = bpy.data.images.load(
                str(asset_dir / "line01" / f"{name}.png"),
                check_existing=False)
            icon_images[name] = icon_image
            icon_image.colorspace_settings.name = "sRGB"
            icon_image.alpha_mode = "STRAIGHT"
            icon_textures[name] = gpu.texture.from_image(icon_image)
        surface_shader = _round_shader(gpu)
        image_shader = _image_shader(gpu)
        icon_shader = _icon_shader(gpu)
        line_shader = _line_shader(gpu)
        card = ReferenceCard(
            bpy, gpu, blf, batch_for_shader,
            context.preferences.system.ui_scale,
            surface_shader, image_shader, line_shader,
            icon_images, icon_textures, icon_shader)
        if getattr(context.preferences, "themes", ()):
            card.refresh_theme(context)
        return card
    except Exception:
        icon_textures.clear()
        for icon_image in icon_images.values():
            try:
                bpy.data.images.remove(icon_image)
            except (ReferenceError, RuntimeError, ValueError):
                pass
        raise
