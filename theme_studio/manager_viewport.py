"""Owned GPU offscreen target for pixel-clipped manager content."""


class OffscreenViewport:
    def __init__(self, card):
        self.card = card
        self.offscreen = None
        self.size = None
        self.pixel_bounds = None
        self.shader = None

    def prepare(self, bounds):
        pixel_bounds = _pixel_bounds(bounds)
        x, y, width, height = pixel_bounds
        if width <= 0 or height <= 0:
            old, self.offscreen = self.offscreen, None
            self.size = None
            self.pixel_bounds = pixel_bounds
            if old is not None:
                old.free()
            return
        if (width, height) == self.size:
            self.pixel_bounds = pixel_bounds
            return
        replacement = self.card.gpu.types.GPUOffScreen(
            width, height, format="RGBA16F")
        old, self.offscreen = self.offscreen, replacement
        self.size = width, height
        self.pixel_bounds = pixel_bounds
        if old is not None:
            old.free()

    def draw(self, bounds, draw_content):
        pixel_bounds = _pixel_bounds(bounds)
        x, y, width, height = pixel_bounds
        if (width <= 0 or height <= 0 or self.offscreen is None
                or self.size != (width, height)
                or self.pixel_bounds != pixel_bounds):
            return
        gpu = self.card.gpu
        if self.shader is None:
            self.shader = _create_composite_shader(gpu)
        previous_viewport = gpu.state.viewport_get()
        previous_blend = gpu.state.blend_get()
        try:
            with self.offscreen.bind():
                gpu.state.viewport_set(0, 0, width, height)
                gpu.state.active_framebuffer_get().clear(color=(0, 0, 0, 0))
                with gpu.matrix.push_pop(), gpu.matrix.push_pop_projection():
                    gpu.matrix.load_identity()
                    gpu.matrix.load_projection_matrix(
                        _offscreen_projection(pixel_bounds))
                    draw_content()

            gpu.state.viewport_set(*previous_viewport)
            gpu.state.blend_set("ALPHA_PREMULT")
            self.shader.bind()
            self.shader.uniform_float(
                "ModelViewProjectionMatrix",
                gpu.matrix.get_projection_matrix() @
                gpu.matrix.get_model_view_matrix())
            self.shader.uniform_sampler("image", self.offscreen.texture_color)
            self.card.batch_for_shader(
                self.shader, "TRI_FAN", {
                    "pos": ((x, y), (x + width, y),
                            (x + width, y + height),
                            (x, y + height)),
                    "texCoord": ((0, 0), (1, 0), (1, 1), (0, 1))}).draw(
                        self.shader)
        finally:
            gpu.state.blend_set(previous_blend)
            gpu.state.viewport_set(*previous_viewport)

    def close(self):
        offscreen, self.offscreen = self.offscreen, None
        self.size = None
        self.pixel_bounds = None
        self.shader = None
        self.card = None
        if offscreen is not None:
            offscreen.free()


def _pixel_bounds(bounds):
    x, y, width, height = bounds
    left, bottom = round(x), round(y)
    right, top = round(x + width), round(y + height)
    return left, bottom, right - left, top - bottom


def _offscreen_projection(viewport):
    from mathutils import Matrix

    x, y, width, height = viewport
    return Matrix((
        (2 / width, 0, 0, -1 - 2 * x / width),
        (0, 2 / height, 0, -1 - 2 * y / height),
        (0, 0, -1, 0),
        (0, 0, 0, 1)))


def _create_composite_shader(gpu):
    info = gpu.types.GPUShaderCreateInfo()
    info.push_constant("MAT4", "ModelViewProjectionMatrix")
    info.sampler(0, "FLOAT_2D", "image")
    info.vertex_in(0, "VEC2", "pos")
    info.vertex_in(1, "VEC2", "texCoord")
    interface = gpu.types.GPUStageInterfaceInfo("manager_offscreen_interface")
    interface.smooth("VEC2", "uv")
    info.vertex_out(interface)
    info.fragment_out(0, "VEC4", "fragColor")
    info.vertex_source("""
    void main() {
      uv = texCoord;
      gl_Position = ModelViewProjectionMatrix * vec4(pos, 0.0, 1.0);
    }
    """)
    info.fragment_source("""
    void main() {
      fragColor = texture(image, uv);
    }
    """)
    return gpu.shader.create_from_info(info)
