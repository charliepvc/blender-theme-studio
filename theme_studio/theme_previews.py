"""Render compact palette previews from native Blender theme XML."""

import struct
import zlib
import xml.etree.ElementTree as ET


_WIDTH = 336
_HEIGHT = 160
_BASE = (24, 28, 34)
_DOCTYPE = b"<!DOCTYPE"


def _rgb(value):
    if not isinstance(value, str) or len(value) not in (7, 9) or value[0] != "#":
        raise ValueError("invalid color")
    try:
        channels = bytes.fromhex(value[1:])
    except ValueError as exc:
        raise ValueError("invalid color") from exc
    if len(channels) not in (3, 4):
        raise ValueError("invalid color")
    if len(channels) == 3:
        return tuple(channels)
    alpha = channels[3] / 255
    return tuple(round(channel * alpha + base * (1 - alpha))
                 for channel, base in zip(channels[:3], _BASE))


def _png_chunk(kind, data):
    body = kind + data
    return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xffffffff)


def _render(colors):
    pixels = bytearray()
    for y in range(_HEIGHT):
        for x in range(_WIDTH):
            if y < 24:
                color = colors["header"]
            elif 12 <= x < 324 and 36 <= y < 148:
                if 20 <= x < 116:
                    color = colors["inner_sel"] if 68 <= y < 104 else colors["inner"]
                elif 124 <= x < 220:
                    color = colors["tool_inner"]
                else:
                    color = colors["back"]
                # Restrained interface cues: small title text and swatch labels.
                if (y in range(44, 47) and 24 <= x < 66) or (y in range(76, 79) and 24 <= x < 54):
                    color = colors["text"]
                if 76 <= y < 79 and 72 <= x < 108:
                    color = colors["text_sel"]
            else:
                color = colors["back"]
            pixels.extend((*color, 255))
    raw = b"".join(b"\0" + pixels[y * _WIDTH * 4:(y + 1) * _WIDTH * 4]
                   for y in range(_HEIGHT))
    return (b"\x89PNG\r\n\x1a\n"
            + _png_chunk(b"IHDR", struct.pack(">IIBBBBB", _WIDTH, _HEIGHT, 8, 6, 0, 0, 0))
            + _png_chunk(b"IDAT", zlib.compress(raw, 9))
            + _png_chunk(b"IEND", b""))


def render_theme_preview(xml_bytes: bytes) -> bytes | None:
    """Return deterministic 336 × 160 PNG preview, or None for invalid theme XML."""
    if not isinstance(xml_bytes, bytes) or _DOCTYPE in xml_bytes.upper():
        return None
    try:
        root = ET.fromstring(xml_bytes)
        if root.tag != "bpy":
            return None
        theme = root.find("./Theme")
        if theme is None or root.find("./ThemeStyle") is None:
            return None
        regular = theme.find("./user_interface/ThemeUserInterface/wcol_regular/ThemeWidgetColors")
        tool = theme.find("./user_interface/ThemeUserInterface/wcol_tool/ThemeWidgetColors")
        if regular is None:
            regular = theme.find("./user_interface/ThemeUserInterface/wcol_regular")
        if tool is None:
            tool = theme.find("./user_interface/ThemeUserInterface/wcol_tool")
        generic = theme.find("./topbar/ThemeTopBar/space/ThemeSpaceGeneric")
        if regular is None or tool is None or generic is None:
            return None
        values = {
            "inner": regular.get("inner"),
            "inner_sel": regular.get("inner_sel"),
            "text": regular.get("text"),
            "text_sel": regular.get("text_sel"),
            "tool_inner": tool.get("inner"),
            "back": generic.get("back"),
            "header": generic.get("header"),
        }
        colors = {name: _rgb(value) for name, value in values.items()}
        return _render(colors)
    except (ET.ParseError, ValueError, TypeError):
        return None
