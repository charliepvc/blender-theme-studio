"""Production factory and lifecycle for the custom Theme Manager surface."""

from importlib import import_module
import os
from pathlib import Path
import sys


def _module(name):
    return import_module(f"{__package__}.{name}")


def registered_sync_protocol(bpy_module, modules=None):
    modules = sys.modules if modules is None else modules
    operator_class = getattr(
        getattr(bpy_module, "types", None),
        "THEME_STUDIO_OT_load_native_theme", None)
    module_name = getattr(operator_class, "__module__", None)
    registered_module = (
        modules.get(module_name) if isinstance(module_name, str) else None)
    native = getattr(registered_module, "native_themes", None)
    protocol = getattr(native, "THEME_SYNC_PROTOCOL", None)
    return type(protocol) is int and protocol >= 1


def preferred_native_library(context, bpy_module):
    operator_class = getattr(
        getattr(bpy_module, "types", None),
        "THEME_STUDIO_OT_load_native_theme", None)
    module_name = getattr(operator_class, "__module__", None)
    if not isinstance(module_name, str) or "." not in module_name:
        return None
    addon_name = module_name.rpartition(".")[0]
    addons = getattr(getattr(context, "preferences", None), "addons", None)
    addon = addons.get(addon_name) if addons is not None else None
    preferences = getattr(addon, "preferences", None)
    path = getattr(preferences, "native_library_path", None)
    return path if isinstance(path, str) and path else None


def create_content(context, gpu_module, bpy_module=None):
    if bpy_module is None:
        import bpy as bpy_module
    import blf
    from gpu_extras.batch import batch_for_shader

    browser_data = _module("browser_data")
    card = _module("manager_card")
    composition = _module("manager_composition")
    details = _module("manager_details")
    favorites_module = _module("manager_favorites")
    grid = _module("manager_grid")
    sidebar = _module("manager_sidebar")
    tags_module = _module("manager_tags")
    toolbar = _module("manager_toolbar")
    native_themes = _module("native_themes")
    applied = _module("manager_applied")

    sync_names = (
        "configured_libraries", "plan_library_sync",
        "execute_library_sync", "confirmed_theme_pairs")
    sync_callbacks = {
        name: getattr(native_themes, name, None) for name in sync_names}
    sync_error = None
    try:
        config_dir = bpy_module.utils.user_resource(
            "CONFIG", path="theme_studio_manager", create=False)
        if not config_dir:
            raise OSError("Blender returned no CONFIG path")
        favorites_dir = Path(config_dir)
        favorites = favorites_module.FavoritesStore(
            favorites_dir / "favorites.json")
        tags = tags_module.TagsStore(favorites_dir / "tags.json")
    except Exception as exc:
        favorites = favorites_module.UnavailableFavoritesStore(exc)
        tags = tags_module.UnavailableTagsStore(exc)

    records = browser_data.load_themes(
        context,
        preview_size=browser_data.browser_preview.MANAGER_PREVIEW_SIZE)
    pair_reader = sync_callbacks["confirmed_theme_pairs"]
    if callable(pair_reader):
        try:
            records = browser_data.merge_confirmed_pairs(
                records, pair_reader(context))
        except Exception:
            sync_error = "Could not verify existing theme pairs"

    card_content = card.create_reference_card(
        context, bpy_module, gpu_module, blf, batch_for_shader)
    try:
        card_content.prepare_previews(records)
        card_content.retain_previews(records)
        gallery = grid.ThemeCardGrid(
            card_content, context.preferences.system.ui_scale,
            card.THEME_PREVIEW_SIZE, records=records,
            favorites=favorites, tags=tags)
        theme_ui = context.preferences.themes[0].user_interface
        colors = getattr(card_content, "theme_colors", {})
        panel_fill = (*colors.get(
            "sidebar", theme_ui.panel_back)[:3], 1.0)
        panel_text = colors.get("regular_text", theme_ui.panel_text)
        control_fill = colors.get("regular_inner", theme_ui.panel_back)

        def refresh_records(fresh_context, preferred_filepath):
            refreshed = browser_data.load_themes(
                fresh_context,
                preview_size=browser_data.browser_preview.MANAGER_PREVIEW_SIZE)
            current_pairs = sync_callbacks["confirmed_theme_pairs"](
                fresh_context)
            refreshed = browser_data.merge_confirmed_pairs(
                refreshed, current_pairs, preferred_filepath)
            card_content.prepare_previews(refreshed)
            card_content.retain_previews(refreshed)
            return refreshed

        content = composition.ThemeManagerContent(
            gallery, details.ThemeDetailsPanel(
                card_content, panel_fill, panel_text,
                applied=False, data_mode=True, favorites=favorites,
                tags=tags),
            context.preferences.system.ui_scale,
            toolbar.ThemeManagerToolbar(
                card_content, control_fill, panel_text,
                context.preferences.system.ui_scale, grid=gallery),
            sidebar.ThemeManagerSidebar(
                card_content, panel_fill, panel_text,
                context.preferences.system.ui_scale,
                theme_count=len(records),
                favorite_count=sum(
                    gallery._is_favorite(item) for item in records),
                tag_counts=gallery.tag_counts),
            sync_callbacks=sync_callbacks,
            refresh_callback=refresh_records,
            sync_error=sync_error,
            sync_capability=lambda _context: registered_sync_protocol(
                bpy_module),
            preferred_library=lambda fresh_context: preferred_native_library(
                fresh_context, bpy_module),
            applied_receipt=applied.AppliedReceipt(),
            theme_snapshot=lambda fresh_context: applied.fingerprint(
                fresh_context.preferences.themes[0],
                bpy_module.app.version,
                (getattr(bpy_module.app, "build_hash", b"").decode(
                    "ascii", "replace")
                 if isinstance(getattr(
                     bpy_module.app, "build_hash", b""), bytes)
                 else str(getattr(bpy_module.app, "build_hash", "")))))
        translations = getattr(getattr(bpy_module, "app", None),
                               "translations", None)
        translate = getattr(translations, "pgettext_iface", None)
        if callable(translate):
            content.translate = lambda label: translate(label, "Theme Studio")
        return content
    except Exception:
        card_content.close()
        raise


_surface = None
_bpy = None


def register(
        bpy_module=None, *, operator_idname="view3d.theme_manager_surface",
        add_view_menu=False):
    global _surface, _bpy
    if bpy_module is None:
        import bpy as bpy_module
    unregister()
    surface = _module("manager_surface")
    try:
        surface.register(
            bpy_module,
            content_factory=lambda context, gpu: create_content(
                context, gpu, bpy_module),
            operator_idname=operator_idname,
            add_view_menu=add_view_menu)
    except Exception:
        surface.unregister(bpy_module)
        raise
    _surface, _bpy = surface, bpy_module


def unregister():
    global _surface, _bpy
    if _surface is not None:
        _surface.unregister(_bpy)
        _surface = None
        _bpy = None


def suspend_surface_input():
    callback = getattr(_surface, "suspend_active_input", None)
    return callback() if callable(callback) else False


def resume_surface_input(runtime_token):
    callback = getattr(_surface, "resume_active_input", None)
    return callback(runtime_token) if callable(callback) else False


def refresh_surface_after_import(context, filepath, runtime_token):
    callback = getattr(_surface, "refresh_active_content", None)
    return (
        callback(context, filepath, runtime_token)
        if callable(callback) else False)


def refresh_surface_after_delete(context, runtime_token):
    callback = getattr(_surface, "refresh_deleted_content", None)
    return callback(context, runtime_token) if callable(callback) else False


def acknowledge_surface_apply(
        context, filepath, digest, runtime_token, nonce):
    if (_surface is None or runtime_token is None
            or runtime_token.closed or _surface._runtime is not runtime_token):
        return False
    try:
        surface = sys.modules.get(f"{__package__}.manager_surface")
        callback = getattr(surface, "acknowledge_applied", None)
        if (surface is None or _surface is not surface
                or getattr(surface, "__name__", None)
                != f"{__package__}.manager_surface"
                or not callable(callback)
                or runtime_token.content is None):
            return False
        applied = _module("manager_applied")
        identity = applied.canonical_source_identity(filepath, digest)
        if identity is None:
            return False
        content = runtime_token.content
        content.applied_receipt.cache_identity(filepath, identity)
        if applied.digest_file(filepath) != digest:
            return False
        if _bpy is None or runtime_token.bpy is not _bpy:
            return False
        current = getattr(context, "preferences", None)
        themes = getattr(current, "themes", None)
        if themes is None or len(themes) != 1:
            return False
        snapshot = applied.fingerprint(
            context.preferences.themes[0],
            _bpy.app.version,
            getattr(_bpy.app, "build_hash", b"").decode(
                "ascii", "replace")
            if isinstance(getattr(_bpy.app, "build_hash", b""), bytes)
            else str(getattr(_bpy.app, "build_hash", "")))
        return callback(
            runtime_token, nonce, filepath, digest, identity, snapshot)
    except Exception:
        return False


def validate_surface_apply(runtime_token, filepath, digest, nonce):
    if (_surface is None or runtime_token is None or runtime_token.closed
            or _surface._runtime is not runtime_token
            or runtime_token.content is None):
        return False
    try:
        applied = _module("manager_applied")
        identity = applied.canonical_source_identity(filepath, digest)
        content = runtime_token.content
        receipt = getattr(content, "applied_receipt", None)
        if receipt is None:
            return False
        source_digest = applied.digest_file(filepath)
        pending = getattr(receipt, "pending", None)
        selected = getattr(getattr(content, "grid", None), "selected_record", None)
        signature = selected.get("signature", "") if selected else ""
        selected_digest = signature.partition(":")[0] if isinstance(signature, str) else ""
        selected_path = os.path.normcase(os.path.normpath(
            os.fspath(selected.get("filepath", "")))) if selected else ""
        requested_path = os.path.normcase(os.path.normpath(os.fspath(filepath)))
        if identity is not None and selected is not None:
            receipt.cache_identity(filepath, identity)
            receipt.cache_identity(selected["filepath"], identity)
        return bool(
            identity is not None
            and source_digest == digest
            and selected is not None
            and selected_path == requested_path
            and selected_digest == digest
            and pending is not None and pending[0] == nonce
            and pending[1] == identity and pending[2] is runtime_token
            and getattr(content, "_apply_runtime_token", None) is runtime_token)
    except Exception:
        return False


def open_manager(context, bpy_module=None):
    if bpy_module is None:
        import bpy as bpy_module
    def window_region(area):
        if getattr(area, "type", None) != "VIEW_3D":
            return None
        return next((region for region in getattr(area, "regions", ())
                     if getattr(region, "type", None) == "WINDOW"), None)

    windows = tuple(getattr(context.window_manager, "windows", ()))
    current_window = getattr(context, "window", None)
    ordered_windows = ((current_window,) + tuple(
        window for window in windows if window is not current_window))
    for window in ordered_windows:
        screen = getattr(window, "screen", None)
        areas = tuple(getattr(screen, "areas", ()))
        current_area = getattr(context, "area", None) if window is current_window else None
        area = current_area if window_region(current_area) is not None else next(
            (candidate for candidate in areas if window_region(candidate) is not None), None)
        region = window_region(area) if area is not None else None
        if region is None:
            continue
        break
    else:
        raise RuntimeError("Open the Theme Browser in a 3D View.")
    with bpy_module.context.temp_override(
            window=window, area=area, region=region):
        return bpy_module.ops.view3d.theme_manager_surface("INVOKE_DEFAULT")
