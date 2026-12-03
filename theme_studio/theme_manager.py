"""Searchable native-theme manager section for Blender Preferences."""

from pathlib import Path
import tempfile
import hashlib

from . import manager_runtime, native_themes, theme_previews, translations


def searchable_presets(presets, query=""):
    query = query.casefold().strip()
    return tuple(item for item in presets if not query or query in item[0].casefold()
                  or source_label(item[2]).casefold().find(query) >= 0)


def manager_sections(presets, query=""):
    items = searchable_presets(presets, query)
    return (tuple(item for item in items if not item[2]),
            tuple(item for item in items if item[2]))


def filtered_presets(presets, query="", source="ALL"):
    return tuple(item for item in searchable_presets(presets, query)
                 if source == "ALL" or (source == "PERSONAL") == bool(item[2]))


def preview_icon_scale(size, width=None):
    if size == "AUTO":
        return 4.0 if width is not None and width < 480 else 8.0 if width is not None and width >= 840 else 6.0
    return {"LARGE": 8.0, "MEDIUM": 6.0, "COMPACT": 4.0}.get(size, 6.0)


def preview_icon_id(image_name, icon_ids):
    return icon_ids.get(image_name, 0) if image_name else 0


def display_theme_name(name):
    return name.replace("_", " ")


def theme_enum_identifier(filepath):
    return hashlib.sha256(str(Path(filepath).resolve()).encode("utf-8")).hexdigest()


def manager_enum_selection(presets, query="", source="ALL", selected_filepath=""):
    visible = filtered_presets(presets, query, source)
    selected = selected_preset(visible, selected_filepath)
    if selected is not None:
        return selected
    return next((item for item in visible if len(item) > 3 and item[3]),
                visible[0] if visible else None)


def manager_enum_items(presets, icon_ids, query="", source="ALL"):
    presets = tuple(presets)
    visible_paths = {item[1] for item in filtered_presets(
        ((item[0], item[1], item[2]) for item in presets), query, source)}
    return tuple((theme_enum_identifier(filepath), display_theme_name(name), source_label(is_user),
                  icon_ids.get(image_name, "NONE"), index)
                 for index, (name, filepath, is_user, image_name) in enumerate(presets, 1)
                 if filepath in visible_paths)


def selected_preset(presets, filepath):
    return next((item for item in presets
                 if (item[1] if isinstance(item, (tuple, list)) else item.filepath) == filepath), None)


def can_rename(preset):
    return bool(preset and preset[2])


def load_preview_icon(collection, icon_cache, name, filepath, *, refresh=False):
    if not refresh and name in icon_cache:
        return icon_cache[name]
    if name in icon_cache:
        if name in collection:
            del collection[name]
        del icon_cache[name]
    icon_cache[name] = collection.load(name, str(filepath), "IMAGE").icon_id
    return icon_cache[name]


def remove_preview_icon(collection, icon_cache, name):
    if collection is not None and name in icon_cache:
        if name in collection:
            del collection[name]
        del icon_cache[name]


def clear_preview_icons(collection, icon_cache, remove_collection):
    if collection is None:
        icon_cache.clear()
        return
    for name in tuple(icon_cache):
        if name in collection:
            del collection[name]
    icon_cache.clear()
    remove_collection(collection)


def source_label(is_user):
    return translations.iface("User preset" if is_user else "Built-in")


MANAGER_TRANSLATION_SOURCES = (
    "Refresh Themes", "Apply Theme", "Apply", "Create/Refresh Preview", "Delete Theme",
    "Palette preview unavailable", "Built-in", "User preset", "Refresh", "Delete", "Menus",
    "Search themes", "Delete selected user theme? This cannot be undone.",
    "Unverified library copy will remain.",
    "Preview unavailable; theme remains in the list",
    "No Blender theme presets were found.",
    "Themes", "Selected theme", "Rename theme", "Name", "Preview size", "Select theme",
    "Theme preset selection expired. Choose again.",
    "Rename changes only this user preset; Asset Library copies remain unchanged.",
    "All", "Personal", "Automatic", "Large", "Medium", "Compact", "Details",
    "Active", "Selected", "No themes match your search.",
)

_manager_enum_items = ()


def _manager_theme_items(_wm, _context):
    return _manager_enum_items


def _manager_theme_changed(wm, _context):
    identifier = wm.theme_studio_manager_theme
    item = next((item for item in wm.theme_studio_manager_items if item.enum_id == identifier), None)
    if item is not None:
        wm.theme_studio_manager_selected = item.filepath
        wm.theme_studio_manager_name = item.name


def _refresh_manager_enum(wm, selected_path=None):
    global _manager_enum_items
    presets = tuple((item.name, item.filepath, item.is_user, item.image_name)
                    for item in wm.theme_studio_manager_items)
    query = wm.theme_studio_manager_search
    source = wm.theme_studio_manager_source
    current = selected_path or wm.theme_studio_manager_selected
    selected = manager_enum_selection(presets, query, source, current)
    _manager_enum_items = manager_enum_items(presets, _preview_icon_ids, query, source)
    if selected is None:
        wm.theme_studio_manager_selected = ""
        wm.theme_studio_manager_name = ""
        return
    wm.theme_studio_manager_selected = selected[1]
    wm.theme_studio_manager_name = selected[0]
    wm.theme_studio_manager_theme = theme_enum_identifier(selected[1])


def _manager_filter_changed(wm, context):
    _refresh_manager_enum(wm)


def _manager_selected(wm):
    return selected_preset(wm.theme_studio_manager_items, wm.theme_studio_manager_selected)


def card_actions(filepath, is_user):
    actions = (("theme_studio.manager_apply", filepath),
               ("theme_studio.manager_actions", filepath, is_user))
    return actions


def remove_unused_image(image, remove):
    if image is None or image.users:
        return False
    remove(image)
    return True


def preview_target(cache_dir, key):
    identity = hashlib.sha256((key[0] + "\0" + key[1]).encode("utf-8")).hexdigest()
    return Path(cache_dir) / (identity + ".png")


def cached_preview(preview_cache, path_images, key, *, refresh=False):
    if refresh:
        return None
    image_name = preview_cache.get(key)
    if image_name:
        path_images[key[0]] = image_name
    return image_name


def store_preview(preview_cache, path_images, key, image_name):
    for old_key in tuple(preview_cache):
        if old_key[0] == key[0] and old_key != key:
            del preview_cache[old_key]
    preview_cache[key] = image_name
    path_images[key[0]] = image_name


def image_has_other_path_reference(path_images, filepath, image_name):
    return any(path != filepath and name == image_name for path, name in path_images.items())


def best_effort_preview(filepath, render):
    try:
        return render(filepath)
    except Exception:
        return None


def update_preview_item(item, image_name):
    if not image_name:
        return False
    item.image_name = image_name
    item.preview_error = False
    return True


def populate_manager(wm, discover, preview):
    try:
        presets = discover()
    except Exception as error:
        wm.theme_studio_manager_status = f"{translations.iface('No Blender theme presets were found.')} ({error})"
        wm.theme_studio_manager_loaded = False
        return False
    try:
        wm.theme_studio_manager_items.clear()
        for name, filepath, is_user in presets:
            item = wm.theme_studio_manager_items.add()
            item.name, item.filepath, item.is_user = name, filepath, is_user
            item.enum_id = theme_enum_identifier(filepath)
            try:
                item.source_hash = hashlib.sha256(Path(filepath).read_bytes()).hexdigest()
            except OSError:
                item.source_hash = ""
            item.image_name = best_effort_preview(filepath, preview) or ""
            item.preview_error = not bool(item.image_name)
    except Exception as error:
        try:
            wm.theme_studio_manager_items.clear()
        except Exception:
            pass
        wm.theme_studio_manager_status = f"{translations.iface('No Blender theme presets were found.')} ({error})"
        wm.theme_studio_manager_loaded = False
        return False
    wm.theme_studio_manager_status = ""
    wm.theme_studio_manager_loaded = True
    return True


def rollback_registration(owner, created_properties, registered_classes, unregister_class):
    for name in reversed(created_properties):
        if hasattr(owner, name):
            delattr(owner, name)
    for cls in reversed(registered_classes):
        try:
            unregister_class(cls)
        except Exception:
            pass


try:
    import bpy
    import bpy.utils.previews as bpy_previews
except ImportError:  # Allows pure helper tests outside Blender.
    bpy = None
    bpy_previews = None


_cache_dir = None
_preview_cache = {}
_owned_images = set()
_path_images = {}
_registered_classes = []
_preview_icons = None
_preview_icon_ids = {}


if bpy is not None:
    class ThemeManagerItem(bpy.types.PropertyGroup):
        name: bpy.props.StringProperty()
        filepath: bpy.props.StringProperty(subtype="FILE_PATH")
        is_user: bpy.props.BoolProperty()
        image_name: bpy.props.StringProperty()
        preview_error: bpy.props.BoolProperty()
        source_hash: bpy.props.StringProperty()
        enum_id: bpy.props.StringProperty()

    class THEME_STUDIO_OT_manager_refresh(bpy.types.Operator):
        bl_idname = "theme_studio.manager_refresh"
        bl_label = "Refresh Themes"
        bl_translation_context = translations.CONTEXT

        def execute(self, context):
            _populate(context.window_manager)
            return {'FINISHED'}

    class THEME_STUDIO_OT_manager_open(bpy.types.Operator):
        bl_idname = "theme_studio.manager_open"
        bl_label = "Manage Themes"
        bl_translation_context = translations.CONTEXT

        def invoke(self, context, event):
            try:
                result = manager_runtime.open_manager(context, bpy)
                if 'CANCELLED' not in result:
                    return {'FINISHED'}
            except Exception as error:
                self.report({'ERROR'}, translations.iface(str(error)))
                return {'CANCELLED'}
            self.report(
                {'ERROR'},
                translations.iface("Open the Theme Browser in a 3D View."))
            return {'CANCELLED'}

        def draw(self, context):
            draw(self.layout, context)

        def execute(self, context):
            return {'FINISHED'}

    class THEME_STUDIO_OT_manager_rename(bpy.types.Operator):
        bl_idname = "theme_studio.manager_rename"
        bl_label = "Rename theme"
        bl_translation_context = translations.CONTEXT

        def execute(self, context):
            wm = context.window_manager
            item = selected_preset(wm.theme_studio_manager_items, wm.theme_studio_manager_selected)
            if item is None or not item.is_user:
                self.report({'ERROR'}, translations.iface("Rename theme"))
                return {'CANCELLED'}
            try:
                expected = Path(item.filepath).read_bytes()
                if not item.source_hash or hashlib.sha256(expected).hexdigest() != item.source_hash:
                    raise ValueError(translations.iface("Theme preset selection expired. Choose again."))
                renamed_path = native_themes.rename_native_theme(
                    context, item.filepath, wm.theme_studio_manager_name, expected_bytes=expected)
            except Exception as error:
                self.report({'ERROR'}, str(error))
                return {'CANCELLED'}
            wm.theme_studio_manager_loaded = False
            _populate(wm, selected_path=renamed_path)
            return {'FINISHED'}

    class THEME_STUDIO_OT_manager_apply(bpy.types.Operator):
        bl_idname = "theme_studio.manager_apply"
        bl_label = "Apply Theme"
        bl_translation_context = translations.CONTEXT
        filepath: bpy.props.StringProperty(subtype="FILE_PATH")

        def execute(self, context):
            native_themes.apply_native_theme(context, self.filepath)
            return {'FINISHED'}

    class THEME_STUDIO_OT_manager_preview(bpy.types.Operator):
        bl_idname = "theme_studio.manager_preview"
        bl_label = "Create/Refresh Preview"
        bl_translation_context = translations.CONTEXT
        filepath: bpy.props.StringProperty(subtype="FILE_PATH")

        def execute(self, context):
            if not refresh_item_preview(context.window_manager, self.filepath):
                self.report({'WARNING'}, translations.iface("Preview unavailable; theme remains in the list"))
            return {'FINISHED'}

    class THEME_STUDIO_OT_manager_actions(bpy.types.Operator):
        bl_idname = "theme_studio.manager_actions"
        bl_label = "Menus"
        bl_translation_context = translations.CONTEXT
        filepath: bpy.props.StringProperty(subtype="FILE_PATH")
        is_user: bpy.props.BoolProperty()

        def invoke(self, context, event):
            return context.window_manager.invoke_popup(self, width=220)

        def draw(self, context):
            layout = self.layout
            op = layout.operator("theme_studio.manager_preview", text=translations.iface("Create/Refresh Preview"))
            op.filepath = self.filepath
            if self.is_user:
                op = layout.operator("theme_studio.manager_delete", text=translations.iface("Delete"))
                op.filepath = self.filepath

    class THEME_STUDIO_OT_manager_delete(bpy.types.Operator):
        bl_idname = "theme_studio.manager_delete"
        bl_label = "Delete Theme"
        bl_translation_context = translations.CONTEXT
        filepath: bpy.props.StringProperty(subtype="FILE_PATH")

        def invoke(self, context, event):
            try:
                self.plan = native_themes.plan_native_theme_deletion(context, self.filepath)
            except Exception as error:
                self.report({'ERROR'}, f"{translations.iface('Delete Theme')}: {error}")
                return {'CANCELLED'}
            return context.window_manager.invoke_props_dialog(self, width=560)

        def draw(self, context):
            layout = self.layout
            layout.label(text=translations.iface("Delete selected user theme? This cannot be undone."), icon="ERROR")
            for path in self.plan["paths"]:
                layout.label(text=str(path))
            if self.plan["unverified_paths"]:
                layout.label(text=translations.iface("Unverified library copy will remain."), icon="INFO")

        def execute(self, context):
            try:
                native_themes.delete_native_theme(context, self.filepath, expected=self.plan["expected"])
            except Exception as error:
                self.report({'ERROR'}, f"{translations.iface('Delete Theme')}: {error}")
                return {'CANCELLED'}
            _populate(context.window_manager)
            return {'FINISHED'}

    _CLASSES = (ThemeManagerItem, THEME_STUDIO_OT_manager_refresh,
                THEME_STUDIO_OT_manager_open,
                THEME_STUDIO_OT_manager_rename, THEME_STUDIO_OT_manager_apply,
                THEME_STUDIO_OT_manager_preview, THEME_STUDIO_OT_manager_actions,
                THEME_STUDIO_OT_manager_delete)

def _image_for(filepath, refresh=False):
    global _cache_dir, _preview_cache, _preview_icons
    data = Path(filepath).read_bytes()
    key = (str(Path(filepath).resolve()), hashlib.sha256(data).hexdigest())
    cached = cached_preview(_preview_cache, _path_images, key, refresh=refresh)
    if cached:
        return cached
    png = theme_previews.render_theme_preview(data)
    if png is None:
        return None
    if _cache_dir is None:
        _cache_dir = tempfile.TemporaryDirectory(prefix="theme-studio-")
    target = preview_target(_cache_dir.name, key)
    target.write_bytes(png)
    image = bpy.data.images.load(str(target), check_existing=True)
    if refresh:
        image.reload()
    if _preview_icons is None:
        _preview_icons = bpy_previews.new()
    load_preview_icon(_preview_icons, _preview_icon_ids, image.name, target, refresh=refresh)
    old_name = _path_images.get(key[0])
    if old_name and old_name != image.name:
        old_image = bpy.data.images.get(old_name)
        shared = image_has_other_path_reference(_path_images, key[0], old_name)
        if not shared:
            remove_preview_icon(_preview_icons, _preview_icon_ids, old_name)
        if not shared and remove_unused_image(old_image, bpy.data.images.remove):
            _owned_images.discard(old_name)
    store_preview(_preview_cache, _path_images, key, image.name)
    _owned_images.add(image.name)
    return image.name


def refresh_item_preview(wm, filepath):
    item = next((item for item in wm.theme_studio_manager_items if item.filepath == filepath), None)
    if item is None:
        return False
    item.image_name = best_effort_preview(filepath, lambda path: _image_for(path, refresh=True)) or ""
    item.preview_error = not bool(item.image_name)
    return bool(item.image_name)


def _populate(wm, selected_path=None):
    loaded = populate_manager(wm, native_themes.native_theme_presets, _image_for)
    if loaded:
        _refresh_manager_enum(wm, selected_path)
    return loaded


def draw(layout, context):
    """Draw a compact native thumbnail selector and selected-theme actions."""
    if bpy is None:
        return
    wm = context.window_manager
    if not wm.theme_studio_manager_loaded:
        _populate(wm)
    if wm.theme_studio_manager_status:
        layout.label(text=wm.theme_studio_manager_status, icon="ERROR")
    row = layout.row(align=True)
    row.prop(wm, "theme_studio_manager_search", text="", icon="VIEWZOOM", placeholder=translations.iface("Search themes"))
    row.operator("theme_studio.manager_refresh", text="", icon="FILE_REFRESH")
    row = layout.row(align=True)
    row.prop(wm, "theme_studio_manager_source", expand=True)
    row.prop(wm, "theme_studio_manager_preview_size", text="")
    presets = filtered_presets(((item.name, item.filepath, item.is_user)
                                for item in wm.theme_studio_manager_items),
                               wm.theme_studio_manager_search, wm.theme_studio_manager_source)
    selected = _manager_selected(wm)
    if presets and selected:
        selection = layout.row(align=True).split(factor=0.34, align=True)
        preview = selection.column(align=True)
        scale = preview_icon_scale(wm.theme_studio_manager_preview_size, 460)
        if selected.image_name:
            preview.template_icon(icon_value=preview_icon_id(selected.image_name, _preview_icon_ids),
                                  scale=scale)
        else:
            preview.label(text=translations.iface("Palette preview unavailable"), icon="INFO")
        identity = selection.column(align=True)
        identity.label(text=display_theme_name(selected.name), icon="IMAGE_DATA")
        identity.label(text=source_label(selected.is_user),
                       icon="USER" if selected.is_user else "WORLD")
        if _is_active_theme(context, selected.filepath):
            identity.label(text=translations.iface("Active"), icon="CHECKMARK")
        choose = identity.row(align=True)
        choose.label(text=translations.iface("Select theme"))
        choose.template_icon_view(wm, "theme_studio_manager_theme", show_labels=True,
                                  scale=1.5, scale_popup=scale)
    elif not presets:
        layout.label(text=translations.iface("No themes match your search."), icon="INFO")
    footer = layout.row(align=True)
    footer.enabled = selected is not None
    footer.prop(wm, "theme_studio_manager_details", text=translations.iface("Details"),
                toggle=True, icon="INFO")
    footer.separator_spacer()
    apply = footer.operator("theme_studio.manager_apply", text=translations.iface("Apply"), icon="CHECKMARK")
    if selected:
        apply.filepath = selected.filepath
        more = footer.operator("theme_studio.manager_actions", text="", icon="DOWNARROW_HLT")
        more.filepath, more.is_user = selected.filepath, selected.is_user
    if selected and wm.theme_studio_manager_details:
        detail = layout.box()
        detail.label(text=translations.iface("Selected theme"), icon="IMAGE_DATA")
        detail.label(text=source_label(selected.is_user),
                     icon="USER" if selected.is_user else "WORLD")
        if selected.is_user:
            detail.prop(wm, "theme_studio_manager_name", text=translations.iface("Name"))
            detail.operator("theme_studio.manager_rename", text=translations.iface("Rename"), icon="GREASEPENCIL")


def _is_active_theme(context, filepath):
    return any(getattr(theme, "filepath", "") == filepath
               for theme in getattr(getattr(context, "preferences", None), "themes", ()))


def _active_theme_filepath(context):
    return next((getattr(theme, "filepath", "")
                 for theme in getattr(getattr(context, "preferences", None), "themes", ())
                 if getattr(theme, "filepath", "")), "")


def refresh_saved_theme(filepath: str) -> bool:
    """Best-effort preview refresh; never mutates active Blender theme."""
    if bpy is None:
        return False
    try:
        image_name = best_effort_preview(filepath, lambda path: _image_for(path, refresh=True))
        if not image_name:
            return False
        for wm in bpy.data.window_managers:
            item = next((item for item in wm.theme_studio_manager_items if item.filepath == filepath), None)
            if item is not None:
                update_preview_item(item, image_name)
                _refresh_manager_enum(wm, filepath)
        return True
    except Exception:
        return False


def register():
    if bpy is None:
        return
    registered, created_properties = [], []
    try:
        for cls in _CLASSES:
            bpy.utils.register_class(cls)
            registered.append(cls)
        bpy.types.WindowManager.theme_studio_manager_items = bpy.props.CollectionProperty(type=ThemeManagerItem)
        created_properties.append("theme_studio_manager_items")
        bpy.types.WindowManager.theme_studio_manager_loaded = bpy.props.BoolProperty(default=False)
        created_properties.append("theme_studio_manager_loaded")
        bpy.types.WindowManager.theme_studio_manager_status = bpy.props.StringProperty()
        created_properties.append("theme_studio_manager_status")
        bpy.types.WindowManager.theme_studio_manager_selected = bpy.props.StringProperty(options={"SKIP_SAVE"})
        created_properties.append("theme_studio_manager_selected")
        bpy.types.WindowManager.theme_studio_manager_name = bpy.props.StringProperty(options={"SKIP_SAVE"})
        created_properties.append("theme_studio_manager_name")
        bpy.types.WindowManager.theme_studio_manager_search = bpy.props.StringProperty(
            options={"SKIP_SAVE"}, update=_manager_filter_changed)
        created_properties.append("theme_studio_manager_search")
        bpy.types.WindowManager.theme_studio_manager_preview_size = bpy.props.EnumProperty(
            items=(("AUTO", "Automatic", "Fit readable columns to the dialog width"),
                   ("LARGE", "Large", "Large previews"), ("MEDIUM", "Medium", "Medium previews"),
                   ("COMPACT", "Compact", "Compact previews")), default="AUTO", options={"SKIP_SAVE"})
        created_properties.append("theme_studio_manager_preview_size")
        bpy.types.WindowManager.theme_studio_manager_source = bpy.props.EnumProperty(
            items=(("ALL", "All", "All themes"), ("BUILTIN", "Built-in", "Bundled themes"),
                   ("PERSONAL", "Personal", "Personal themes")), default="ALL", options={"SKIP_SAVE"},
            update=_manager_filter_changed)
        created_properties.append("theme_studio_manager_source")
        bpy.types.WindowManager.theme_studio_manager_theme = bpy.props.EnumProperty(
            items=_manager_theme_items, options={"SKIP_SAVE"}, update=_manager_theme_changed)
        created_properties.append("theme_studio_manager_theme")
        bpy.types.WindowManager.theme_studio_manager_details = bpy.props.BoolProperty(default=False, options={"SKIP_SAVE"})
        created_properties.append("theme_studio_manager_details")
        manager_runtime.register(bpy)
        _registered_classes.extend(registered)
    except Exception:
        rollback_registration(bpy.types.WindowManager, created_properties, registered, bpy.utils.unregister_class)
        raise


def unregister():
    global _cache_dir, _preview_icons, _manager_enum_items
    if bpy is None:
        return
    manager_runtime.unregister()
    for name in ("theme_studio_manager_details", "theme_studio_manager_theme", "theme_studio_manager_source", "theme_studio_manager_preview_size", "theme_studio_manager_search", "theme_studio_manager_name", "theme_studio_manager_selected", "theme_studio_manager_status", "theme_studio_manager_loaded", "theme_studio_manager_items"):
        if hasattr(bpy.types.WindowManager, name):
            delattr(bpy.types.WindowManager, name)
    for image_name in tuple(_owned_images):
        image = bpy.data.images.get(image_name)
        if remove_unused_image(image, bpy.data.images.remove):
            _owned_images.discard(image_name)
    _preview_cache.clear()
    _path_images.clear()
    _manager_enum_items = ()
    clear_preview_icons(_preview_icons, _preview_icon_ids, bpy_previews.remove)
    _preview_icons = None
    if _cache_dir is not None:
        _cache_dir.cleanup()
        _cache_dir = None
    rollback_registration(bpy.types.WindowManager, (), _registered_classes, bpy.utils.unregister_class)
    _registered_classes.clear()
