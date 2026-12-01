"""
Cliente de chat con salas — Interfaz temática retro-cute High-DPI.
Compatible con servidor sala de chat.py (USERS|, TYPING|, /typing, /cambiar:).
"""
import array
import base64
import colorsys
import ctypes
from datetime import datetime
import hashlib
import math
import os
import queue
import random
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import tkinter as tk
import tkinter.font as tkfont
import wave
import zlib
from tkinter import messagebox

try:
    import winsound          # solo existe en Windows
except ImportError:
    winsound = None


def activar_dpi():
    """Activa DPI Awareness en Windows antes de crear Tk para evitar escalado pixelado."""
    if sys.platform != "win32":
        return
    for fn in (
        lambda: ctypes.windll.shcore.SetProcessDpiAwareness(2),   # Per-Monitor v2
        lambda: ctypes.windll.shcore.SetProcessDpiAwareness(1),   # System DPI aware
        lambda: ctypes.windll.user32.SetProcessDPIAware(),
    ):
        try:
            fn()
            return
        except Exception:
            continue


def aplicar_barra_os(ventana, color_fondo, color_texto):
    """Pinta la barra de título nativa de Windows 10/11 acorde a la paleta de la sala."""
    if sys.platform != "win32":
        return
    try:
        ventana.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(ventana.winfo_id())
        if not hwnd:
            hwnd = ventana.winfo_id()
        dwm = ctypes.windll.dwmapi

        def _colorref(hex_color):
            r = int(hex_color[1:3], 16)
            g = int(hex_color[3:5], 16)
            b = int(hex_color[5:7], 16)
            return ctypes.c_int((b << 16) | (g << 8) | r)

        val_oscuro = ctypes.c_int(0)
        for attr in (20, 19):
            dwm.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val_oscuro), ctypes.sizeof(val_oscuro))
        caption = _colorref(color_fondo)
        text_c = _colorref(color_texto)
        dwm.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption), ctypes.sizeof(caption))
        dwm.DwmSetWindowAttribute(hwnd, 36, ctypes.byref(text_c), ctypes.sizeof(text_c))
    except Exception:
        pass


HOST = "192.168.0.111"      # Cambia por la IP del servidor (o edítalo en el login)
PORT = 5000

DPI_SCALE = 1.0


def px(valor):
    """Convierte unidades lógicas (96 DPI) a píxeles físicos exactos del monitor."""
    if valor == 0:
        return 0
    return max(1, round(valor * DPI_SCALE))


def elegir_fuentes():
    """Selecciona tipografías limpias y redondeadas disponibles en el sistema."""
    try:
        disponibles = set(tkfont.families())
    except Exception:
        disponibles = set()
    ui = next(
        (f for f in ("Segoe UI Variable Text", "Segoe UI", "Quicksand", "Nunito", "DejaVu Sans") if f in disponibles),
        "Segoe UI",
    )
    mono = next(
        (f for f in ("Cascadia Code", "Cascadia Mono", "Consolas", "DejaVu Sans Mono") if f in disponibles),
        "Consolas",
    )
    return ui, mono


FUENTE = "Segoe UI"
FUENTE_MONO = "Consolas"
FUENTE_EMOJI = "Segoe UI Emoji"
EMOJIS = True

# ============================================================ PALETAS POR SALA
PALETAS_SALA = {
    "Fiesta": dict(
        EXE="Fiesta.exe",
        DESC="Globos, confeti, destellos y celebración",
        EXT_A="#f7dcf2",
        EXT_B="#dce6ff",
        EXT_GRID="#ecd2f5",
        VENTANA="#ffdbe9",
        BARRA_TITULO="#ffc7df",
        SUBBARRA="#ffeaf3",
        CHAT_A="#c8dcff",
        CHAT_B="#f8d2ea",
        CHAT_GRID="#e1d3f5",
        BORDE="#592842",
        SOMBRA="#c795b0",
        BOTON="#ff92c2",
        BOTON_HOVER="#ff79b4",
        BOTON_TXT="#ffffff",
        BOTON_SUAVE="#fff7fa",
        BURBUJA_MIA="#ff92c2",
        BURBUJA_MIA_TXT="#ffffff",
        BURBUJA_OTRO="#fff9fc",
        BURBUJA_OTRO_TXT="#592842",
        ACENTO="#ff6fa8",
        TEXTO="#592842",
        MUTED="#996480",
        INPUT_BG="#fffbfd",
        ONLINE="#22c55e",
        MODO_ANIM="subir",
        SPRITES=("globo_rosa", "globo_amarillo", "globo_celeste", "globo_lila", "confeti", "estrella", "corazon", "lazo"),
        EXT_SPRITES=("globo_rosa", "globo_amarillo", "globo_celeste", "nube", "estrella", "corazon", "fresa", "lazo"),
    ),
    "Juegos": dict(
        EXE="Juegos.exe",
        DESC="Arcade, controles, monedas y partidas",
        EXT_A="#d5f7e8",
        EXT_B="#dce5ff",
        EXT_GRID="#c4ebd9",
        VENTANA="#dcf7eb",
        BARRA_TITULO="#bff0da",
        SUBBARRA="#ecfcf5",
        CHAT_A="#cfe9ff",
        CHAT_B="#d2f7e5",
        CHAT_GRID="#bfe6d8",
        BORDE="#23473c",
        SOMBRA="#8ebda9",
        BOTON="#45d19e",
        BOTON_HOVER="#30be8a",
        BOTON_TXT="#ffffff",
        BOTON_SUAVE="#f4fff9",
        BURBUJA_MIA="#52d6a4",
        BURBUJA_MIA_TXT="#11362a",
        BURBUJA_OTRO="#f9fffc",
        BURBUJA_OTRO_TXT="#23473c",
        ACENTO="#2bb884",
        TEXTO="#23473c",
        MUTED="#598274",
        INPUT_BG="#fcfffd",
        ONLINE="#22c55e",
        MODO_ANIM="rebotar",
        SPRITES=("gamepad", "moneda", "trofeo", "dado", "corazon_pixel", "estrella_oro"),
        EXT_SPRITES=("gamepad", "trofeo", "moneda", "dado", "estrella_oro", "corazon_pixel", "nube"),
    ),
    "Musica": dict(
        EXE="Musica.exe",
        DESC="Notas musicales, vinilos y melodía en vivo",
        EXT_A="#dce8ff",
        EXT_B="#ebdcff",
        EXT_GRID="#cedbf8",
        VENTANA="#e4e8ff",
        BARRA_TITULO="#cdd6ff",
        SUBBARRA="#f0f3ff",
        CHAT_A="#d5e4ff",
        CHAT_B="#eadbff",
        CHAT_GRID="#cfd4f5",
        BORDE="#2b2e5e",
        SOMBRA="#9aa2cf",
        BOTON="#7f8cff",
        BOTON_HOVER="#6674f5",
        BOTON_TXT="#ffffff",
        BOTON_SUAVE="#f7f8ff",
        BURBUJA_MIA="#8692ff",
        BURBUJA_MIA_TXT="#ffffff",
        BURBUJA_OTRO="#fbfbff",
        BURBUJA_OTRO_TXT="#2b2e5e",
        ACENTO="#6370f2",
        TEXTO="#2b2e5e",
        MUTED="#686d9e",
        INPUT_BG="#fcfdff",
        ONLINE="#22c55e",
        MODO_ANIM="flotar",
        SPRITES=("corchea", "doble_nota", "vinilo", "audifonos", "onda", "estrella_lila"),
        EXT_SPRITES=("corchea", "doble_nota", "vinilo", "audifonos", "onda", "nube", "estrella_lila"),
    ),
}

SALAS_ORDEN = ("Fiesta", "Juegos", "Musica")

CATEGORIAS_EMOJI = {
    "Caras": "😀 😁 😂 🤣 😊 😍 😘 😎 🤩 🥳 😜 🤔 😅 😭 😡 😴 😇 🙄 😱 🤗 😋 😉 🙂 😢",
    "Gestos": "👍 👎 👏 🙌 🙏 💪 👋 🤞 🤝 👀 💯 🔥 ✨ 💖 💔 😈 🎯 ⭐ 💥 🙈 🙉 🙊 👌 🤘",
    "Fiesta": "🎉 🎊 🎈 🎂 🍰 🍕 🍔 🍟 🍻 🥂 🍾 🎁 💃 🕺 🎤 🍿 🍩 🍫 🍦 🍭 🍹 🎆 🎇 🥳",
    "Juegos": "🎮 ⚽ 🏀 🏆 🥇 🎯 🎲 🧩 👾 🚀 🎳 🏓 🏈 🎰 🃏 🏹 🥊 🏎 🚗 🛡 💣 👑 🎱 🏅",
    "Música": "🎵 🎶 🎧 🎸 🎹 🥁 🎷 🎺 🎻 🎤 📻 🔊 🎼 💿 📀 🎬 🎙 🔔 🎪 🎭 📣 🪘 🪗 💫",
}
CATEGORIA_SALA = {"Fiesta": "Fiesta", "Juegos": "Juegos", "Musica": "Música"}

_ATAJOS = [
    (":)", "🙂"), (":-)", "🙂"), (":(", "🙁"), (":-(", "🙁"), (";)", "😉"), ("<3", "💖"),
    (":D", "😄"), (":P", "😛"), (":fiesta:", "🎉"), (":pelota:", "⚽"), (":gol:", "⚽"),
    (":musica:", "🎵"), (":fuego:", "🔥"), (":risa:", "😂"), (":corazon:", "💖"),
    (":ok:", "👍"), (":aplauso:", "👏"), (":cohete:", "🚀"), (":trofeo:", "🏆"),
]
EMOTICONOS = [
    (
        re.compile(
            ("(?<![A-Za-z0-9])" if t[-1].isalpha() and not t.endswith(":") else "")
            + re.escape(t)
            + ("(?![A-Za-z])" if t[-1].isalpha() and not t.endswith(":") else "")
        ),
        e,
    )
    for t, e in _ATAJOS
]


def con_emojis(texto):
    if EMOJIS:
        for patron, emoji in EMOTICONOS:
            texto = patron.sub(emoji, texto)
    return texto


PATRON = re.compile(r"^\[(\d{2}:\d{2}:\d{2})\] ([^:]+): (.*)$")


# ============================================================ COLORES Y UTILIDADES
def _rgb(color):
    return int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)


def mezclar(c1, c2, t):
    r1, g1, b1 = _rgb(c1)
    r2, g2, b2 = _rgb(c2)
    return "#%02x%02x%02x" % (
        int(r1 + (r2 - r1) * t),
        int(g1 + (g2 - g1) * t),
        int(b1 + (b2 - b1) * t),
    )


def color_usuario(nombre, borde_tema):
    d = hashlib.md5(nombre.lower().encode("utf-8")).digest()
    r, g, b = colorsys.hsv_to_rgb(d[0] / 256, 0.72, 0.56)
    base = "#%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255))
    return mezclar(base, borde_tema, 0.25)


# =============================================== MOTOR GRÁFICO ANTI-ALIAS (PNG)
_ESQUINAS = {}
_SPRITES = {}
_FONDOS = {}
AVATARES = {}


def muestrear(ancho, alto, capas, ss=4):
    """Supermuestreo ss×ss: todos los iconos, avatares y curvas sin bordes pixelados."""
    n = ss * ss
    capas_rgb = [(_rgb(c), f) for c, f in reversed(capas)]
    filas = []
    for py in range(alto):
        fila = []
        for px_i in range(ancho):
            sr = sg = sb = golpes = 0
            for j in range(ss):
                y = py + (j + 0.5) / ss
                for i in range(ss):
                    x = px_i + (i + 0.5) / ss
                    for (r, g, b), f in capas_rgb:
                        if f(x, y):
                            sr += r
                            sg += g
                            sb += b
                            golpes += 1
                            break
            fila.append(
                (sr // golpes, sg // golpes, sb // golpes, 255 * golpes // n)
                if golpes else (0, 0, 0, 0)
            )
        filas.append(fila)
    return filas


def _a_imagen(filas):
    alto, ancho = len(filas), len(filas[0])
    crudo = b"".join(b"\x00" + bytes(v for px_v in fila for v in px_v) for fila in filas)

    def trozo(tipo, datos):
        return (
            struct.pack(">I", len(datos))
            + tipo
            + datos
            + struct.pack(">I", zlib.crc32(tipo + datos) & 0xFFFFFFFF)
        )

    png = (
        b"\x89PNG\r\n\x1a\n"
        + trozo(b"IHDR", struct.pack(">IIBBBBB", ancho, alto, 8, 6, 0, 0, 0))
        + trozo(b"IDAT", zlib.compress(crudo, 6))
        + trozo(b"IEND", b"")
    )
    return tk.PhotoImage(data=base64.b64encode(png).decode("ascii"))


# --- Primitivas geométricas SDF
def _rect_red(x0, y0, x1, y1, r):
    def f(x, y):
        if not (x0 <= x <= x1 and y0 <= y <= y1):
            return False
        cx = min(max(x, x0 + r), x1 - r)
        cy = min(max(y, y0 + r), y1 - r)
        return (x - cx) ** 2 + (y - cy) ** 2 <= r * r
    return f


def _circulo(cx, cy, r):
    return lambda x, y: (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def _elipse(cx, cy, rx, ry):
    return lambda x, y: ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0


def _anillo(cx, cy, r_ext, r_int):
    re2, ri2 = r_ext * r_ext, r_int * r_int
    return lambda x, y: ri2 <= (x - cx) ** 2 + (y - cy) ** 2 <= re2


def _dist_seg(px_v, py_v, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    denom = dx * dx + dy * dy
    if denom == 0:
        return math.hypot(px_v - ax, py_v - ay)
    t = ((px_v - ax) * dx + (py_v - ay) * dy) / denom
    t = 0.0 if t < 0.0 else 1.0 if t > 1.0 else t
    return math.hypot(px_v - (ax + t * dx), py_v - (ay + t * dy))


def _trazo(segmentos, grosor):
    mitad = grosor / 2.0
    return lambda x, y: any(_dist_seg(x, y, *s) <= mitad for s in segmentos)


def _arco(cx, cy, r, ang0, ang1, grosor):
    mitad = grosor / 2.0
    a0, a1 = math.radians(ang0), math.radians(ang1)

    def f(x, y):
        dx, dy = x - cx, y - cy
        d = math.hypot(dx, dy)
        if abs(d - r) > mitad:
            return False
        ang = math.atan2(dy, dx)
        return a0 <= ang <= a1
    return f


def _dentro_poli(pts, x, y):
    dentro, j = False, len(pts) - 1
    for i, (xi, yi) in enumerate(pts):
        xj, yj = pts[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            dentro = not dentro
        j = i
    return dentro


def _poli_redondo(pts, k, r):
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    chico = [(cx + (x - cx) * k, cy + (y - cy) * k) for x, y in pts]
    lados = [(a[0], a[1], b[0], b[1]) for a, b in zip(chico, chico[1:] + chico[:1])]
    return lambda x, y: _dentro_poli(chico, x, y) or any(_dist_seg(x, y, *s) <= r for s in lados)


def _corazon_fn(cx, cy, esc):
    def f(x, y):
        X = (x - cx) / esc
        Y = 0.12 + (cy - y) / esc
        return (X * X + Y * Y - 1) ** 3 - X * X * Y ** 3 <= 0
    return f


def _estrella4_fn(cx, cy, r_out, r_in):
    pts = []
    for i in range(8):
        ang = math.radians(-90 + i * 45)
        r = r_out if i % 2 == 0 else r_in
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    return _poli_redondo(pts, 0.88, 0.4)


def _estrella5_fn(cx, cy, r_out, r_in):
    pts = []
    for i in range(10):
        ang = math.radians(-90 + i * 36)
        r = r_out if i % 2 == 0 else r_in
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    return _poli_redondo(pts, 0.84, 0.7)


# --- Sprites temáticos e iconos de interfaz (PNG anti-aliased)
def crear_sprite(nombre, borde="#592842", tamano_dp=28):
    """Dibuja sprites temáticos grandes y suaves sin pixelación."""
    tam = px(tamano_dp)
    clave = (nombre, borde, tam)
    if clave in _SPRITES:
        return _SPRITES[clave]

    s = tam / 32.0
    capas = []

    if nombre in ("globo_rosa", "globo_amarillo", "globo_celeste", "globo_lila"):
        colores_globo = {
            "globo_rosa": ("#ff94c4", "#ffd9ec"),
            "globo_amarillo": ("#ffe078", "#fff6c7"),
            "globo_celeste": ("#7dd3fc", "#d9f3ff"),
            "globo_lila": ("#c4b5fd", "#ece6ff"),
        }
        relleno, brillo = colores_globo[nombre]
        hilo = _trazo(
            [(16 * s, 21.5 * s, 14.0 * s, 25.2 * s),
             (14.0 * s, 25.2 * s, 17.5 * s, 28.4 * s),
             (17.5 * s, 28.4 * s, 15.2 * s, 31.2 * s)],
            1.4 * s,
        )
        nudo = _poli_redondo([(16 * s, 19.6 * s), (13.4 * s, 22.4 * s), (18.6 * s, 22.4 * s)], 0.85, 0.5 * s)
        capas = [
            (borde, hilo),
            (borde, _elipse(16 * s, 11.4 * s, 8.8 * s, 10.2 * s)),
            (borde, nudo),
            (relleno, _elipse(16 * s, 11.4 * s, 7.3 * s, 8.7 * s)),
            (brillo, _elipse(12.8 * s, 8.0 * s, 2.0 * s, 3.0 * s)),
        ]
    elif nombre in ("estrella", "estrella_oro", "estrella_lila"):
        relleno = "#ffe57f" if nombre != "estrella_lila" else "#c4b5fd"
        capas = [
            (borde, _estrella4_fn(16 * s, 16 * s, 12.2 * s, 4.4 * s)),
            (relleno, _estrella4_fn(16 * s, 16 * s, 10.2 * s, 3.0 * s)),
            ("#ffffff", _circulo(14.5 * s, 14 * s, 1.6 * s)),
        ]
    elif nombre in ("corazon", "corazon_pixel"):
        relleno = "#ff7fb2" if nombre == "corazon" else "#ff5e7e"
        capas = [
            (borde, _corazon_fn(16 * s, 16.5 * s, 10.5 * s)),
            (relleno, _corazon_fn(16 * s, 16.5 * s, 8.8 * s)),
            ("#ffd4e6", _elipse(12.2 * s, 12.2 * s, 2.2 * s, 1.4 * s)),
        ]
    elif nombre == "confeti":
        capas = [
            (borde, _rect_red(4.5 * s, 8.5 * s, 15.5 * s, 15.5 * s, 2.5 * s)),
            ("#7dd3fc", _rect_red(6 * s, 10 * s, 14 * s, 14 * s, 1.4 * s)),
            (borde, _circulo(22.5 * s, 11 * s, 4.4 * s)),
            ("#fde047", _circulo(22.5 * s, 11 * s, 3.0 * s)),
            (borde, _circulo(16 * s, 23.2 * s, 4.0 * s)),
            ("#f9a8d4", _circulo(16 * s, 23.2 * s, 2.6 * s)),
        ]
    elif nombre == "lazo":
        izq = _poli_redondo([(16 * s, 16 * s), (5 * s, 9.5 * s), (5 * s, 22.5 * s)], 0.88, 1.8 * s)
        der = _poli_redondo([(16 * s, 16 * s), (27 * s, 9.5 * s), (27 * s, 22.5 * s)], 0.88, 1.8 * s)
        izq_i = _poli_redondo([(16 * s, 16 * s), (7.2 * s, 11.4 * s), (7.2 * s, 20.6 * s)], 0.88, 1.1 * s)
        der_i = _poli_redondo([(16 * s, 16 * s), (24.8 * s, 11.4 * s), (24.8 * s, 20.6 * s)], 0.88, 1.1 * s)
        capas = [
            (borde, izq), (borde, der),
            ("#ff99c8", izq_i), ("#ff99c8", der_i),
            (borde, _circulo(16 * s, 16 * s, 4.0 * s)),
            ("#ffd1e6", _circulo(16 * s, 16 * s, 2.6 * s)),
        ]
    elif nombre == "nube":
        def n_shape(extra):
            return lambda x, y: (
                _circulo(11 * s, 17 * s, (5.5 + extra) * s)(x, y)
                or _circulo(16.5 * s, 13.5 * s, (6.5 + extra) * s)(x, y)
                or _circulo(22 * s, 17 * s, (5.0 + extra) * s)(x, y)
                or _rect_red((8 - extra) * s, (16 - extra) * s, (24 + extra) * s, (22 + extra) * s, 3 * s)(x, y)
            )
        capas = [(borde, n_shape(1.4)), ("#ffffff", n_shape(0.0)), ("#e5f2ff", _rect_red(9 * s, 19.5 * s, 23 * s, 21.6 * s, 1 * s))]
    elif nombre == "fresa":
        cuerpo = _poli_redondo([(16 * s, 26.5 * s), (8 * s, 14 * s), (12 * s, 9 * s), (20 * s, 9 * s), (24 * s, 14 * s)], 0.9, 2.2 * s)
        cuerpo_i = _poli_redondo([(16 * s, 24.8 * s), (9.6 * s, 14.2 * s), (12.8 * s, 10.4 * s), (19.2 * s, 10.4 * s), (22.4 * s, 14.2 * s)], 0.9, 1.5 * s)
        hojas = _poli_redondo([(16 * s, 12.5 * s), (10 * s, 8 * s), (16 * s, 6.5 * s), (22 * s, 8 * s)], 0.88, 1.0 * s)
        capas = [
            (borde, cuerpo), ("#ff6b8b", cuerpo_i),
            (borde, hojas), ("#6ee7b7", _poli_redondo([(16 * s, 11.4 * s), (11.5 * s, 8.2 * s), (16 * s, 7.3 * s), (20.5 * s, 8.2 * s)], 0.88, 0.5 * s)),
            ("#ffe8ef", _circulo(14 * s, 15 * s, 1.0 * s)),
            ("#ffe8ef", _circulo(18 * s, 16 * s, 1.0 * s)),
            ("#ffe8ef", _circulo(16 * s, 19.5 * s, 1.0 * s)),
        ]
    elif nombre == "gamepad":
        capas = [
            (borde, _rect_red(3 * s, 8 * s, 29 * s, 24 * s, 7 * s)),
            ("#a7f3d0", _rect_red(4.5 * s, 9.5 * s, 27.5 * s, 22.5 * s, 5.5 * s)),
            (borde, _trazo([(10 * s, 13 * s, 10 * s, 19 * s), (7 * s, 16 * s, 13 * s, 16 * s)], 2.2 * s)),
            ("#ff7fb2", _circulo(22.5 * s, 14 * s, 1.9 * s)),
            ("#fbbf24", _circulo(19.5 * s, 17.5 * s, 1.9 * s)),
        ]
    elif nombre == "moneda":
        capas = [
            (borde, _circulo(16 * s, 16 * s, 11 * s)),
            ("#fde047", _circulo(16 * s, 16 * s, 9.4 * s)),
            ("#f59e0b", _anillo(16 * s, 16 * s, 7.6 * s, 6.2 * s)),
            ("#fef9c3", _rect_red(14.7 * s, 11 * s, 17.3 * s, 21 * s, 1.2 * s)),
        ]
    elif nombre == "trofeo":
        copa = _poli_redondo([(9 * s, 7 * s), (23 * s, 7 * s), (20.5 * s, 18 * s), (11.5 * s, 18 * s)], 0.9, 1.5 * s)
        pie = _trazo([(16 * s, 17 * s, 16 * s, 24 * s), (11 * s, 24.5 * s, 21 * s, 24.5 * s)], 3.0 * s)
        capas = [
            (borde, _anillo(9 * s, 12 * s, 4.2 * s, 2.2 * s)),
            (borde, _anillo(23 * s, 12 * s, 4.2 * s, 2.2 * s)),
            (borde, pie), (borde, copa),
            ("#fde047", _poli_redondo([(10.5 * s, 8.4 * s), (21.5 * s, 8.4 * s), (19.3 * s, 16.6 * s), (12.7 * s, 16.6 * s)], 0.9, 1.0 * s)),
        ]
    elif nombre == "dado":
        capas = [
            (borde, _rect_red(6 * s, 6 * s, 26 * s, 26 * s, 5 * s)),
            ("#ffffff", _rect_red(7.5 * s, 7.5 * s, 24.5 * s, 24.5 * s, 3.6 * s)),
            (borde, _circulo(12 * s, 12 * s, 1.8 * s)),
            (borde, _circulo(20 * s, 12 * s, 1.8 * s)),
            (borde, _circulo(16 * s, 16 * s, 1.8 * s)),
            (borde, _circulo(12 * s, 20 * s, 1.8 * s)),
            (borde, _circulo(20 * s, 20 * s, 1.8 * s)),
        ]
    elif nombre == "corchea":
        palo = _trazo([(18 * s, 21 * s, 18 * s, 7 * s), (18 * s, 7 * s, 24.5 * s, 11 * s)], 3.6 * s)
        palo_i = _trazo([(18 * s, 21 * s, 18 * s, 7.5 * s), (18 * s, 7.5 * s, 24 * s, 11 * s)], 1.8 * s)
        capas = [
            (borde, palo), (borde, _elipse(13.5 * s, 22 * s, 6.2 * s, 4.8 * s)),
            ("#93c5fd", palo_i), ("#93c5fd", _elipse(13.5 * s, 22 * s, 4.6 * s, 3.2 * s)),
        ]
    elif nombre == "doble_nota":
        estructura = _trazo(
            [(10.5 * s, 22 * s, 10.5 * s, 9 * s), (22.5 * s, 20 * s, 22.5 * s, 6.5 * s), (10.5 * s, 9 * s, 22.5 * s, 6.5 * s)],
            3.6 * s,
        )
        relleno_t = _trazo(
            [(10.5 * s, 22 * s, 10.5 * s, 9 * s), (22.5 * s, 20 * s, 22.5 * s, 6.5 * s), (10.5 * s, 9 * s, 22.5 * s, 6.5 * s)],
            1.8 * s,
        )
        capas = [
            (borde, estructura),
            (borde, _elipse(7.5 * s, 22.5 * s, 5.2 * s, 4.0 * s)),
            (borde, _elipse(19.5 * s, 20.5 * s, 5.2 * s, 4.0 * s)),
            ("#c4b5fd", relleno_t),
            ("#c4b5fd", _elipse(7.5 * s, 22.5 * s, 3.7 * s, 2.5 * s)),
            ("#c4b5fd", _elipse(19.5 * s, 20.5 * s, 3.7 * s, 2.5 * s)),
        ]
    elif nombre == "vinilo":
        capas = [
            (borde, _circulo(16 * s, 16 * s, 12 * s)),
            ("#3f4470", _circulo(16 * s, 16 * s, 10.5 * s)),
            ("#6067a8", _anillo(16 * s, 16 * s, 8.2 * s, 7.2 * s)),
            ("#f9a8d4", _circulo(16 * s, 16 * s, 4.5 * s)),
            ("#ffffff", _circulo(16 * s, 16 * s, 1.5 * s)),
        ]
    elif nombre == "audifonos":
        arco = _arco(16 * s, 16 * s, 9.5 * s, -170, -10, 3.8 * s)
        arco_i = _arco(16 * s, 16 * s, 9.5 * s, -170, -10, 1.9 * s)
        capas = [
            (borde, arco), ("#a5b4fc", arco_i),
            (borde, _rect_red(4.5 * s, 15 * s, 10.5 * s, 24.5 * s, 3.0 * s)),
            (borde, _rect_red(21.5 * s, 15 * s, 27.5 * s, 24.5 * s, 3.0 * s)),
            ("#f9a8d4", _rect_red(6 * s, 16.5 * s, 9 * s, 23 * s, 1.8 * s)),
            ("#f9a8d4", _rect_red(23 * s, 16.5 * s, 26 * s, 23 * s, 1.8 * s)),
        ]
    elif nombre == "onda":
        segs = [(8 * s, 13 * s, 8 * s, 21 * s), (13.3 * s, 8 * s, 13.3 * s, 24 * s),
                (18.6 * s, 11 * s, 18.6 * s, 22 * s), (24 * s, 14 * s, 24 * s, 20 * s)]
        capas = [(borde, _trazo(segs, 4.2 * s)), ("#7dd3fc", _trazo(segs, 2.3 * s))]
    elif nombre == "smiley":
        capas = [
            (borde, _circulo(16 * s, 16 * s, 12 * s)),
            ("#ffe58f", _circulo(16 * s, 16 * s, 10.4 * s)),
            (borde, _circulo(12.2 * s, 13.5 * s, 1.5 * s)),
            (borde, _circulo(19.8 * s, 13.5 * s, 1.5 * s)),
            ("#ff9ec4", _elipse(10 * s, 17 * s, 2.0 * s, 1.2 * s)),
            ("#ff9ec4", _elipse(22 * s, 17 * s, 2.0 * s, 1.2 * s)),
            (borde, _arco(16 * s, 16.5 * s, 5.2 * s, 22, 158, 1.9 * s)),
        ]
    elif nombre == "usuarios":
        c1 = _circulo(12 * s, 11.5 * s, 4.2 * s)
        b1 = _arco(12 * s, 24 * s, 7.2 * s, -155, -25, 4.0 * s)
        c2 = _circulo(21.5 * s, 12.8 * s, 3.4 * s)
        b2 = _arco(21.5 * s, 24 * s, 5.8 * s, -150, -30, 3.4 * s)
        capas = [
            (borde, c2), (borde, b2),
            (borde, c1), (borde, b1),
            ("#a5b4fc", _circulo(21.5 * s, 12.8 * s, 2.0 * s)),
            ("#ff9ec4", _circulo(12 * s, 11.5 * s, 2.6 * s)),
        ]
    else:
        capas = [(borde, _estrella5_fn(16 * s, 16 * s, 11 * s, 5 * s))]

    img = _a_imagen(muestrear(tam, tam, capas, ss=4))
    _SPRITES[clave] = img
    return img


# --- Avatares kawaii deterministas
def avatar_imagen(nombre, tamano_dp=42, borde="#592842"):
    """Genera un avatar mascotita vectorial anti-aliased único para cada nombre."""
    lado = px(tamano_dp)
    clave = (nombre.lower(), lado, borde)
    if clave in AVATARES:
        return AVATARES[clave]

    s = lado / 40.0
    d = hashlib.md5((nombre or "anon").lower().encode("utf-8")).digest()
    especie = d[0] % 4   # 0=gatito, 1=conejito, 2=osito, 3=cachorrito
    r, g, b = colorsys.hsv_to_rgb(d[1] / 256, 0.25, 0.99)
    pelaje = "#%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255))
    r2, g2, b2 = colorsys.hsv_to_rgb(d[2] / 256, 0.58, 0.98)
    mono = "#%02x%02x%02x" % (int(r2 * 255), int(g2 * 255), int(b2 * 255))
    if not nombre:
        especie, pelaje, mono = 0, "#fff5f9", "#ff8ec0"

    capas = []
    if especie == 0:
        o_izq = _poli_redondo([(10 * s, 16 * s), (8.5 * s, 5.5 * s), (17 * s, 11 * s)], 0.9, 1.2 * s)
        o_der = _poli_redondo([(30 * s, 16 * s), (31.5 * s, 5.5 * s), (23 * s, 11 * s)], 0.9, 1.2 * s)
        capas.extend([
            (borde, o_izq), (borde, o_der),
            (pelaje, _poli_redondo([(10.8 * s, 15.5 * s), (9.8 * s, 7.6 * s), (16 * s, 11.5 * s)], 0.9, 0.8 * s)),
            (pelaje, _poli_redondo([(29.2 * s, 15.5 * s), (30.2 * s, 7.6 * s), (24 * s, 11.5 * s)], 0.9, 0.8 * s)),
        ])
    elif especie == 1:
        capas.extend([
            (borde, _elipse(13.5 * s, 11 * s, 4.4 * s, 8.8 * s)),
            (borde, _elipse(26.5 * s, 11 * s, 4.4 * s, 8.8 * s)),
            (pelaje, _elipse(13.5 * s, 11 * s, 3.0 * s, 7.2 * s)),
            (pelaje, _elipse(26.5 * s, 11 * s, 3.0 * s, 7.2 * s)),
            ("#ffd4e5", _elipse(13.5 * s, 11.5 * s, 1.4 * s, 4.4 * s)),
            ("#ffd4e5", _elipse(26.5 * s, 11.5 * s, 1.4 * s, 4.4 * s)),
        ])
    elif especie == 2:
        capas.extend([
            (borde, _circulo(10.5 * s, 11.5 * s, 5.4 * s)),
            (borde, _circulo(29.5 * s, 11.5 * s, 5.4 * s)),
            (pelaje, _circulo(10.5 * s, 11.5 * s, 3.9 * s)),
            (pelaje, _circulo(29.5 * s, 11.5 * s, 3.9 * s)),
            ("#ffd9e6", _circulo(10.5 * s, 11.5 * s, 2.0 * s)),
            ("#ffd9e6", _circulo(29.5 * s, 11.5 * s, 2.0 * s)),
        ])
    else:
        capas.extend([
            (borde, _elipse(8.2 * s, 20.5 * s, 4.8 * s, 7.5 * s)),
            (borde, _elipse(31.8 * s, 20.5 * s, 4.8 * s, 7.5 * s)),
            (mono, _elipse(8.2 * s, 20.5 * s, 3.3 * s, 6.0 * s)),
            (mono, _elipse(31.8 * s, 20.5 * s, 3.3 * s, 6.0 * s)),
        ])

    capas.extend([
        (borde, _elipse(20 * s, 22.5 * s, 13.8 * s, 11.2 * s)),
        (pelaje, _elipse(20 * s, 22.5 * s, 12.2 * s, 9.6 * s)),
        ("#ffb3cf", _elipse(12.2 * s, 24.5 * s, 2.4 * s, 1.4 * s)),
        ("#ffb3cf", _elipse(27.8 * s, 24.5 * s, 2.4 * s, 1.4 * s)),
        (borde, _circulo(14.8 * s, 21.2 * s, 1.6 * s)),
        (borde, _circulo(25.2 * s, 21.2 * s, 1.6 * s)),
        ("#ffffff", _circulo(14.3 * s, 20.6 * s, 0.55 * s)),
        ("#ffffff", _circulo(24.7 * s, 20.6 * s, 0.55 * s)),
        (borde, _arco(18.4 * s, 23.6 * s, 1.6 * s, 15, 165, 1.2 * s)),
        (borde, _arco(21.6 * s, 23.6 * s, 1.6 * s, 15, 165, 1.2 * s)),
    ])
    if especie in (0, 1):
        capas.extend([
            (borde, _poli_redondo([(20 * s, 12 * s), (15 * s, 9.2 * s), (15 * s, 14.8 * s)], 0.88, 0.8 * s)),
            (borde, _poli_redondo([(20 * s, 12 * s), (25 * s, 9.2 * s), (25 * s, 14.8 * s)], 0.88, 0.8 * s)),
            (mono, _poli_redondo([(20 * s, 12 * s), (16 * s, 10 * s), (16 * s, 14 * s)], 0.88, 0.4 * s)),
            (mono, _poli_redondo([(20 * s, 12 * s), (24 * s, 10 * s), (24 * s, 14 * s)], 0.88, 0.4 * s)),
            (borde, _circulo(20 * s, 12 * s, 1.8 * s)),
            ("#fff2f8", _circulo(20 * s, 12 * s, 1.0 * s)),
        ])

    img = _a_imagen(muestrear(lado, lado, capas, ss=4))
    AVATARES[clave] = img
    return img


# --- Fondos tipo tablero pastel + cuadrícula suave
def crear_fondo_tablero(w, h, color_a, color_b, color_grid, celda_dp=34):
    w, h = max(4, int(w)), max(4, int(h))
    cel = max(12, px(celda_dp))
    clave = (w, h, color_a, color_b, color_grid, cel)
    if clave in _FONDOS:
        return _FONDOS[clave]

    b2 = 2 * cel
    tile = tk.PhotoImage(width=b2, height=b2)
    tile.put(color_a, to=(0, 0, cel, cel))
    tile.put(color_b, to=(cel, 0, b2, cel))
    tile.put(color_b, to=(0, cel, cel, b2))
    tile.put(color_a, to=(cel, cel, b2, b2))
    g = max(1, px(1))
    tile.put(color_grid, to=(0, 0, b2, g))
    tile.put(color_grid, to=(0, cel, b2, cel + g))
    tile.put(color_grid, to=(0, 0, g, b2))
    tile.put(color_grid, to=(cel, 0, cel + g, b2))

    img = tk.PhotoImage(width=w, height=h)
    for yy in range(0, h, b2):
        for xx in range(0, w, b2):
            img.tk.call(img.name, "copy", tile.name, "-to", xx, yy, "-compositingrule", "set")

    if len(_FONDOS) > 12:
        _FONDOS.clear()
    _FONDOS[clave] = img
    return img


# --- Recuadros suaves y burbujas bidireccionales (izquierda/derecha, con/sin cola)
def _esquinas(R, g, relleno, borde):
    clave = (R, g, relleno, borde)
    t = _ESQUINAS.get(clave)
    if t is None:
        capas = [(borde, _circulo(R, R, R))]
        if R - g > 0:
            capas.append((relleno, _circulo(R, R, R - g)))
        tl = muestrear(R, R, capas, ss=5)
        t = tuple(
            _a_imagen(f)
            for f in (tl, [r[::-1] for r in tl], tl[::-1], [r[::-1] for r in tl[::-1]])
        )
        _ESQUINAS[clave] = t
    return t


def caja_aa(c, w, h, radio, grosor, relleno, borde, sombra=None, off_sombra=0):
    c.delete("caja")
    w, h = int(w), int(h)
    if w < 4 or h < 4:
        return
    off = px(off_sombra) if sombra else 0
    bw, bh = max(2, w - off), max(2, h - off)
    borde = borde or relleno
    R = int(max(0, min(radio, bw // 2, bh // 2)))
    g = int(max(0, min(grosor, R if R else min(bw, bh) // 2)))
    img = tk.PhotoImage(width=w, height=h)

    def pintar_rect(target, x0, y0, rw, rh, rel, bor):
        def r_put(col, a, b, c2, d2):
            if c2 > a and d2 > b:
                target.put(col, to=(a, b, c2, d2))
        r_put(bor, x0 + R, y0, x0 + rw - R, y0 + rh)
        r_put(bor, x0, y0 + R, x0 + rw, y0 + rh - R)
        r_put(rel, x0 + R, y0 + g, x0 + rw - R, y0 + rh - g)
        r_put(rel, x0 + g, y0 + R, x0 + rw - g, y0 + rh - R)
        if R:
            t = _esquinas(R, g, rel, bor)
            for esq, ex, ey in ((t[0], x0, y0), (t[1], x0 + rw - R, y0),
                                (t[2], x0, y0 + rh - R), (t[3], x0 + rw - R, y0 + rh - R)):
                target.tk.call(target.name, "copy", esq.name, "-to", ex, ey)

    if sombra and off > 0:
        pintar_rect(img, off, off, bw, bh, sombra, sombra)
    pintar_rect(img, 0, 0, bw, bh, relleno, borde)

    c._img_caja = img
    c.create_image(0, 0, image=img, anchor="nw", tags="caja")
    c.tag_lower("caja")


def burbuja_imagen(w, h, radio, grosor, relleno, borde, sombra, cola_w, lado="izq", con_cola=True):
    """Burbuja de chat anti-aliased (cola a izquierda o derecha, con opción sin cola para agrupar)."""
    w, h = max(24, int(w)), max(22, int(h))
    off = px(3)
    bw = max(14, w - cola_w - off)
    bh = max(14, h - off)
    R = int(max(4, min(radio, bw // 2, bh // 2)))
    g = int(max(1, min(grosor, R - 1)))

    img = tk.PhotoImage(width=w, height=h)
    ox_base = cola_w if lado == "izq" else 0

    def put_caja(ox, oy, rel, bor):
        def r_put(col, a, b, c2, d2):
            if c2 > a and d2 > b:
                img.put(col, to=(a, b, c2, d2))
        r_put(bor, ox + R, oy, ox + bw - R, oy + bh)
        r_put(bor, ox, oy + R, ox + bw, oy + bh - R)
        r_put(rel, ox + R, oy + g, ox + bw - R, oy + bh - g)
        r_put(rel, ox + g, oy + R, ox + bw - g, oy + bh - R)
        t = _esquinas(R, g, rel, bor)
        for esq, ex, ey in ((t[0], ox, oy), (t[1], ox + bw - R, oy),
                            (t[2], ox, oy + bh - R), (t[3], ox + bw - R, oy + bh - R)):
            img.tk.call(img.name, "copy", esq.name, "-to", ex, ey)

    put_caja(ox_base + off, off, sombra, sombra)
    put_caja(ox_base, 0, relleno, borde)

    if con_cola:
        tw = cola_w + g + 2
        th = px(16)
        ty = min(bh - th - px(4), px(12))
        if lado == "izq":
            capas_cola = [
                (borde, _poli_redondo([(tw, 0), (1.0, th * 0.45), (tw, th)], 0.92, 0.5)),
                (relleno, _poli_redondo([(tw + 1, g * 1.2), (1.0 + g * 1.7, th * 0.45), (tw + 1, th - g * 1.2)], 0.92, 0.3)),
            ]
            tx_dest = 0
        else:
            capas_cola = [
                (borde, _poli_redondo([(0, 0), (tw - 1.0, th * 0.45), (0, th)], 0.92, 0.5)),
                (relleno, _poli_redondo([(-1, g * 1.2), (tw - 1.0 - g * 1.7, th * 0.45), (-1, th - g * 1.2)], 0.92, 0.3)),
            ]
            tx_dest = max(0, bw - g - 2)
        img_cola = _a_imagen(muestrear(tw, th, capas_cola, ss=4))
        img.tk.call(img.name, "copy", img_cola.name, "-to", tx_dest, ty)
    return img


# ============================================================ WIDGETS RETRO-CUTE
class MarcoVentana(tk.Canvas):
    def __init__(self, padre, fondo, relleno, borde, sombra, grosor_dp=2, radio_dp=16, ajustar=None):
        super().__init__(padre, bg=fondo, width=1, height=1, highlightthickness=0, bd=0)
        self.fondo = fondo
        self.relleno = relleno
        self.borde = borde
        self.sombra = sombra
        self.grosor = max(1, px(grosor_dp))
        self.radio = px(radio_dp)
        self.ajustar = ajustar
        self.off_sombra = 4
        self.margen = int(0.30 * self.radio) + self.grosor + px(2)
        self.interior = tk.Frame(self, bg=relleno)
        self.item = self.create_window(self.margen, self.margen, window=self.interior, anchor="nw")
        self.bind("<Configure>", self._dibujar)
        if ajustar:
            self.interior.bind("<Configure>", lambda e: self._pedir_tamano())
            self.after_idle(self._pedir_tamano)

    def _dibujar(self, e):
        w, h, m = e.width, e.height, self.margen
        off = px(self.off_sombra)
        caja_aa(self, w, h, self.radio, self.grosor, self.relleno, self.borde, self.sombra, self.off_sombra)
        self.coords(self.item, m, m)
        self.itemconfigure(
            self.item,
            width=max(1, w - 2 * m - off),
            height=max(1, h - 2 * m - off),
        )

    def _pedir_tamano(self):
        m2 = 2 * self.margen
        off = px(self.off_sombra)
        ancho = self.interior.winfo_reqwidth() + m2 + off
        alto = self.interior.winfo_reqheight() + m2 + off
        if self.ajustar == "todo" and int(self.cget("width")) != ancho:
            self.configure(width=ancho)
        if int(self.cget("height")) != alto:
            self.configure(height=alto)

    def pintar(self, fondo=None, relleno=None, borde=None, sombra=None):
        if fondo is not None:
            self.fondo = fondo
            self.configure(bg=fondo)
        if relleno is not None:
            self.relleno = relleno
            self.interior.configure(bg=relleno)
        if borde is not None:
            self.borde = borde
        if sombra is not None:
            self.sombra = sombra
        w, h = self.winfo_width(), self.winfo_height()
        if w > 3 and h > 3:
            caja_aa(self, w, h, self.radio, self.grosor, self.relleno, self.borde, self.sombra, self.off_sombra)


class BotonCute(tk.Canvas):
    def __init__(self, padre, fondo, relleno, borde, texto="", fuente=None, fg="#592842",
                 comando=None, icono=None, ancho_dp=None, alto_dp=34, radio_dp=10,
                 grosor_dp=2, hover=None, pad_dp=12, sombra=None):
        super().__init__(
            padre, bg=fondo, width=1, height=1, highlightthickness=0, bd=0,
            cursor="hand2" if comando else "arrow",
        )
        self.fondo = fondo
        self.relleno = relleno
        self.borde = borde
        self.fg = fg
        self.hover = hover
        self.texto = texto
        self.fuente = fuente or (FUENTE, 10, "bold")
        self.icono = icono
        self.radio = px(radio_dp)
        self.grosor = max(1, px(grosor_dp)) if grosor_dp > 0 else 0
        self.pad = px(pad_dp)
        self.sombra = sombra
        self.comando = comando
        self.ancho_fijo = px(ancho_dp) if ancho_dp else None
        self.alto_fijo = px(alto_dp) if alto_dp else None
        self.encima = False
        self._medir()
        self.bind("<Configure>", lambda e: self._redibujar(e.width, e.height))
        if comando:
            self.bind("<Button-1>", lambda e: self.comando())
            self.bind("<Enter>", lambda e: self._pasar(True))
            self.bind("<Leave>", lambda e: self._pasar(False))

    def _medir(self):
        w = h = 0
        if self.icono is not None:
            w += self.icono.width()
            h = max(h, self.icono.height())
        if self.texto:
            f = tkfont.Font(font=self.fuente)
            w += f.measure(self.texto) + (px(6) if self.icono is not None else 0)
            h = max(h, f.metrics("linespace"))
        off = px(2) if self.sombra else 0
        self.configure(
            width=(self.ancho_fijo or (w + 2 * self.pad)) + off,
            height=(self.alto_fijo or (h + px(14))) + off,
        )

    def _redibujar(self, w=None, h=None):
        w = w or (self.winfo_width() if self.winfo_width() > 1 else self.winfo_reqwidth())
        h = h or (self.winfo_height() if self.winfo_height() > 1 else self.winfo_reqheight())
        self.delete("all")
        relleno = self.hover if (self.encima and self.hover) else self.relleno
        borde = self.borde if self.grosor else relleno
        off = 2 if self.sombra else 0
        caja_aa(self, w, h, self.radio, self.grosor, relleno, borde, self.sombra, off)

        off_px = px(off)
        cx = (w - off_px) / 2
        cy = (h - off_px) / 2
        gap = px(6)
        total_w = 0
        if self.icono is not None:
            total_w += self.icono.width()
        if self.texto:
            f = tkfont.Font(font=self.fuente)
            total_w += f.measure(self.texto) + (gap if self.icono is not None else 0)
        x = cx - total_w / 2
        if self.icono is not None:
            self.create_image(x + self.icono.width() / 2, cy, image=self.icono)
            x += self.icono.width() + gap
        if self.texto:
            self.create_text(x, cy, text=self.texto, font=self.fuente, fill=self.fg, anchor="w")

    def _pasar(self, encima):
        self.encima = encima
        self._redibujar()

    def pintar(self, fondo=None, relleno=None, texto=None, fg=None, borde=None, hover=None, icono=None, sombra="__KEEP__"):
        if fondo is not None:
            self.fondo = fondo
            self.configure(bg=fondo)
        if relleno is not None:
            self.relleno = relleno
        if fg is not None:
            self.fg = fg
        if borde is not None:
            self.borde = borde
        if hover is not None:
            self.hover = hover
        if texto is not None:
            self.texto = texto
        if icono is not None:
            self.icono = icono
        if sombra != "__KEEP__":
            self.sombra = sombra
        if texto is not None or icono is not None:
            self._medir()
        self._redibujar()


class EntradaCute(tk.Canvas):
    def __init__(self, padre, fondo, relleno, borde, borde_foco, texto_color, muted_color,
                 fuente, alto_dp=38, radio_dp=10, var=None, ancho_dp=None, pad_dp=12, placeholder=""):
        alto = px(alto_dp)
        ancho = px(ancho_dp) if ancho_dp else px(120)
        super().__init__(padre, bg=fondo, width=ancho, height=alto, highlightthickness=0, bd=0)
        self.fondo = fondo
        self.relleno = relleno
        self.borde = borde
        self.borde_foco = borde_foco
        self.texto_color = texto_color
        self.muted_color = muted_color
        self.grosor = max(1, px(2))
        self.radio = px(radio_dp)
        self.pad = px(pad_dp)
        self.foco = False
        self.placeholder = placeholder
        self._mostrando_ph = False

        self.entry = tk.Entry(
            self, textvariable=var, font=fuente, bg=relleno, fg=texto_color,
            insertbackground=texto_color, relief="flat", bd=0, highlightthickness=0,
        )
        self.caja_entry = self.create_window(self.pad, alto // 2, window=self.entry, anchor="w")
        self.bind("<Configure>", self._dibujar)
        self.bind("<Button-1>", lambda e: self.entry.focus_set())
        self.entry.bind("<FocusIn>", lambda e: self._al_enfocar(True))
        self.entry.bind("<FocusOut>", lambda e: self._al_enfocar(False))
        if placeholder and var is None:
            self._poner_placeholder()

    def _poner_placeholder(self):
        if self.placeholder and not self.entry.get():
            self._mostrando_ph = True
            self.entry.insert(0, self.placeholder)
            self.entry.config(fg=self.muted_color)

    def _quitar_placeholder(self):
        if self._mostrando_ph:
            self._mostrando_ph = False
            self.entry.delete(0, tk.END)
            self.entry.config(fg=self.texto_color)

    def obtener(self):
        return "" if self._mostrando_ph else self.entry.get()

    def limpiar(self):
        self._mostrando_ph = False
        self.entry.delete(0, tk.END)
        self.entry.config(fg=self.texto_color)
        if not self.foco:
            self._poner_placeholder()

    def insertar(self, texto):
        self._quitar_placeholder()
        self.entry.insert(tk.INSERT, texto)
        self.entry.focus_set()

    def _al_enfocar(self, si):
        self.foco = si
        if si:
            self._quitar_placeholder()
        else:
            self._poner_placeholder()
        self._repintar()

    def _repintar(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w > 3 and h > 3:
            caja_aa(self, w, h, self.radio, self.grosor, self.relleno,
                    self.borde_foco if self.foco else self.borde)

    def _dibujar(self, e):
        w, h = e.width, e.height
        caja_aa(self, w, h, self.radio, self.grosor, self.relleno,
                self.borde_foco if self.foco else self.borde)
        self.coords(self.caja_entry, self.pad, h // 2)
        self.itemconfigure(self.caja_entry, width=max(px(20), w - 2 * self.pad))

    def pintar(self, fondo=None, relleno=None, borde=None, borde_foco=None, texto_color=None, muted_color=None, placeholder=None):
        if fondo is not None:
            self.fondo = fondo
            self.configure(bg=fondo)
        if relleno is not None:
            self.relleno = relleno
            self.entry.configure(bg=relleno)
        if borde is not None:
            self.borde = borde
        if borde_foco is not None:
            self.borde_foco = borde_foco
        if texto_color is not None:
            self.texto_color = texto_color
            self.entry.configure(insertbackground=texto_color)
            if not self._mostrando_ph:
                self.entry.configure(fg=texto_color)
        if muted_color is not None:
            self.muted_color = muted_color
            if self._mostrando_ph:
                self.entry.configure(fg=muted_color)
        if placeholder is not None:
            estaba_ph = self._mostrando_ph
            self.placeholder = placeholder
            if estaba_ph:
                self._mostrando_ph = False
                self.entry.delete(0, tk.END)
                self._poner_placeholder()
        self._repintar()


class ScrollbarCute(tk.Canvas):
    def __init__(self, padre, fondo, pulgar, pulgar_hover, borde, comando):
        super().__init__(padre, bg=fondo, width=px(12), highlightthickness=0, bd=0)
        self.fondo = fondo
        self.pulgar = pulgar
        self.pulgar_hover = pulgar_hover
        self.borde = borde
        self.comando = comando
        self.pos = (0.0, 1.0)
        self.encima = False
        self.arrastrando = False
        self._y_ini = 0
        self._pos_ini = 0.0
        self._ultimo = None
        self.bind("<Configure>", lambda e: self._dibujar(forzar=True))
        self.bind("<Enter>", lambda e: self._hover(True))
        self.bind("<Leave>", lambda e: self._hover(False))
        self.bind("<ButtonPress-1>", self._al_pulsar)
        self.bind("<B1-Motion>", self._al_arrastrar)
        self.bind("<ButtonRelease-1>", lambda e: setattr(self, "arrastrando", False))

    def set(self, first, last):
        self.pos = (float(first), float(last))
        self._dibujar()

    def _hover(self, si):
        self.encima = si
        self._dibujar(forzar=True)

    def _al_pulsar(self, e):
        h = max(1, self.winfo_height())
        f, l = self.pos
        if l - f >= 0.999:
            return
        if f * h <= e.y <= l * h:
            self.arrastrando = True
            self._y_ini = e.y
            self._pos_ini = f
        else:
            frac = max(0.0, min(1.0 - (l - f), (e.y / h) - (l - f) / 2))
            self.comando("moveto", frac)

    def _al_arrastrar(self, e):
        if not self.arrastrando:
            return
        h = max(1, self.winfo_height())
        span = self.pos[1] - self.pos[0]
        nuevo = max(0.0, min(1.0 - span, self._pos_ini + (e.y - self._y_ini) / h))
        self.comando("moveto", nuevo)

    def _dibujar(self, forzar=False):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 4 or h < 8:
            return
        f, l = self.pos
        visible = (l - f) < 0.999
        color = self.pulgar_hover if (self.encima or self.arrastrando) else self.pulgar
        estado = (w, h, round(f * h), round(l * h), visible, color, self.fondo, self.borde)
        if not forzar and estado == self._ultimo:
            return
        self._ultimo = estado
        self.delete("all")
        if not visible:
            return
        pad_x = max(1, px(2))
        tw = max(6, w - 2 * pad_x)
        y0 = max(px(2), int(f * h))
        y1 = min(h - px(2), max(y0 + px(26), int(l * h)))
        th = max(10, y1 - y0)
        r = tw // 2
        g = max(1, px(1))
        img = tk.PhotoImage(width=tw, height=th)
        img.put(self.borde, to=(0, r, tw, th - r))
        img.put(self.borde, to=(r, 0, tw - r, th))
        img.put(color, to=(g, r, tw - g, th - r))
        img.put(color, to=(r, g, tw - r, th - g))
        if r > 0:
            esq = _esquinas(r, g, color, self.borde)
            for esq_i, x, y in ((esq[0], 0, 0), (esq[1], tw - r, 0), (esq[2], 0, th - r), (esq[3], tw - r, th - r)):
                img.tk.call(img.name, "copy", esq_i.name, "-to", x, y, "-compositingrule", "set")
        self._img_thumb = img
        self.create_image(pad_x, y0, image=img, anchor="nw")

    def pintar(self, fondo, pulgar, pulgar_hover, borde):
        self.fondo = fondo
        self.pulgar = pulgar
        self.pulgar_hover = pulgar_hover
        self.borde = borde
        self.configure(bg=fondo)
        self._dibujar(forzar=True)


class TarjetaSalaCute(tk.Canvas):
    def __init__(self, padre, fondo, sala, al_click):
        self.w = px(156)
        self.h = px(136)
        super().__init__(padre, bg=fondo, width=self.w, height=self.h,
                         highlightthickness=0, bd=0, cursor="hand2")
        self.fondo = fondo
        self.sala = sala
        self.seleccionada = False
        self.encima = False
        self.al_click = al_click
        self.bind("<Button-1>", lambda e: self.al_click(self.sala))
        self.bind("<Enter>", lambda e: self._hover(True))
        self.bind("<Leave>", lambda e: self._hover(False))
        self._dibujar()

    def _hover(self, si):
        self.encima = si
        self._dibujar()

    def actualizar(self, fondo, seleccionada):
        self.fondo = fondo
        self.seleccionada = seleccionada
        self.configure(bg=fondo)
        self._dibujar()

    def _dibujar(self):
        self.delete("all")
        p = PALETAS_SALA[self.sala]
        if self.seleccionada:
            relleno = p["VENTANA"]
            sombra = p["SOMBRA"]
            grosor = max(2, px(2))
        else:
            relleno = p["SUBBARRA"] if self.encima else p["BOTON_SUAVE"]
            sombra = None
            grosor = max(1, px(1))

        caja_aa(self, self.w, self.h, px(14), grosor, relleno, p["BORDE"], sombra, 3 if sombra else 0)

        sprite_key = p["SPRITES"][0]
        icono = crear_sprite(sprite_key, p["BORDE"], 40)
        self.create_image((self.w - px(3)) / 2, px(34), image=icono)

        self.create_text(
            (self.w - px(3)) / 2, px(70), text=self.sala, fill=p["TEXTO"],
            font=(FUENTE, 11, "bold"), anchor="n",
        )
        self.create_text(
            (self.w - px(3)) / 2, px(94), text=p["DESC"], fill=p["MUTED"],
            font=(FUENTE, 8), width=self.w - px(24), justify="center", anchor="n",
        )


# ============================================================ MÚSICA Y SONIDOS
def generar_melodia(ruta):
    tasa = 22050
    corchea = 0.3
    progresion = [(45, (57, 60, 64)), (41, (53, 57, 60)), (48, (60, 64, 67)), (43, (55, 59, 62))]
    patron = (0, 1, 2, 1, 2, 1, 0, 1)
    total = int(tasa * corchea * len(patron) * len(progresion))
    buf = [0.0] * total

    def nota(midi, inicio, dur, vol):
        f = 440.0 * 2 ** ((midi - 69) / 12)
        n = int(tasa * dur)
        ini = int(tasa * inicio)
        fade = int(0.05 * tasa)
        for i in range(n):
            t = i / tasa
            env = min(1.0, i / (0.01 * tasa)) * math.exp(-3.0 * t)
            if i > n - fade:
                env *= (n - i) / fade
            w = (
                math.sin(2 * math.pi * f * t)
                + 0.35 * math.sin(4 * math.pi * f * t)
                + 0.15 * math.sin(6 * math.pi * f * t)
            )
            buf[(ini + i) % total] += vol * env * w

    for k, (bajo, acorde) in enumerate(progresion):
        base = k * len(patron) * corchea
        nota(bajo, base, corchea * 7, 0.45)
        for j, idx in enumerate(patron):
            nota(acorde[idx] + 12, base + j * corchea, 0.6, 0.30)

    escala = 0.7 * 32767 / max(abs(x) for x in buf)
    datos = array.array("h", (int(x * escala) for x in buf))
    if sys.byteorder == "big":
        datos.byteswap()
    tmp = ruta + ".tmp"
    with wave.open(tmp, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(tasa)
        w.writeframes(datos.tobytes())
    os.replace(tmp, ruta)


def asegurar_sonido_notif():
    """Genera un pop suave de dos notas (140 ms) para notificaciones de mensaje."""
    ruta = os.path.join(tempfile.gettempdir(), "chat_salas_notif.wav")
    if os.path.exists(ruta):
        return ruta
    tasa = 22050
    dur = 0.14
    n = int(tasa * dur)
    buf = []
    for i in range(n):
        t = i / tasa
        f = 1046.5 if t < 0.055 else 1318.5  # C6 -> E6 suave
        local_t = t if t < 0.055 else (t - 0.055)
        env = min(1.0, local_t / 0.008) * math.exp(-24.0 * local_t)
        buf.append(0.35 * env * math.sin(2 * math.pi * f * t))
    datos = array.array("h", (int(x * 32767) for x in buf))
    if sys.byteorder == "big":
        datos.byteswap()
    tmp = ruta + ".tmp"
    with wave.open(tmp, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(tasa)
        w.writeframes(datos.tobytes())
    os.replace(tmp, ruta)
    return ruta


class Musica:
    def __init__(self, avisar):
        self.avisar = avisar
        self.activa = False
        self.proc = None
        self._stop = threading.Event()

    def _archivo(self):
        propio = os.path.join(os.path.dirname(os.path.abspath(__file__)), "musica.wav")
        if os.path.exists(propio):
            return propio
        ruta = os.path.join(tempfile.gettempdir(), "chat_salas_musica.wav")
        if not os.path.exists(ruta):
            generar_melodia(ruta)
        return ruta

    def iniciar(self):
        if self.activa:
            return
        self.activa = True
        self._stop = threading.Event()
        threading.Thread(target=self._reproducir, args=(self._stop,), daemon=True).start()

    def _reproducir(self, stop):
        try:
            ruta = self._archivo()
            if stop.is_set():
                return
            if winsound:
                winsound.PlaySound(ruta, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_LOOP)
                return
            cmd = next(
                (
                    c
                    for c in (
                        ["afplay"],
                        ["paplay"],
                        ["aplay", "-q"],
                        ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"],
                    )
                    if shutil.which(c[0])
                ),
                None,
            )
            if cmd is None:
                self.activa = False
                self.avisar("No encontré un reproductor de audio en este equipo.")
                return
            while not stop.is_set():
                self.proc = subprocess.Popen(cmd + [ruta], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                self.proc.wait()
        except Exception as e:
            self.activa = False
            self.avisar(f"No se pudo reproducir la música: {e}")

    def detener(self):
        if not self.activa:
            return
        self.activa = False
        self._stop.set()
        if winsound:
            winsound.PlaySound(None, winsound.SND_PURGE)
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()


# ============================================================ INTERFAZ Y RED
class ClienteChat:
    def __init__(self):
        global DPI_SCALE, FUENTE, FUENTE_MONO

        activar_dpi()
        self.sock = None
        self.cola = queue.Queue()
        self.nombre = None
        self.sala = "Fiesta"
        self.host_actual = HOST
        self.puerto_actual = PORT
        self.cerrando = False
        self.musica_on = True
        self.maximizada = False
        self.panel_usuarios_visible = True
        self.usuarios_sala = []
        self.mensajes = []
        self.ultimo_dia = None
        self._prev_autor = None
        self.cursor_y = px(14)
        self.mensajes_no_leidos = 0

        # Estado de escritura (/typing)
        self.escribiendo = {}           # autor -> timestamp expiración
        self._ultimo_typing_enviado = 0.0
        self._typing_puntos = 0
        self._typing_job = None

        # Notificaciones y parpadeo de título
        self.en_primer_plano = True
        self.pendientes_titulo = 0
        self._parpadeo_job = None
        self._parpadeo_estado = False
        self._ultimo_sonido = 0.0

        # Animación temática de fondo
        self.anim_job = None
        self.ext_particulas = []
        self.chat_particulas = []
        self._ultimo_w_chat = 0
        self.musica = Musica(lambda t: self.cola.put(f"[{time.strftime('%H:%M:%S')}] [SISTEMA] {t}"))

        self.ventana = tk.Tk()
        DPI_SCALE = max(1.0, self.ventana.winfo_fpixels("1i") / 96.0)
        FUENTE, FUENTE_MONO = elegir_fuentes()

        self.ventana.title("BITSPACE · chat.exe")
        self.ventana.protocol("WM_DELETE_WINDOW", self.cerrar)
        self.ventana.bind("<FocusIn>", self._al_enfocar_ventana)
        self.ventana.bind("<FocusOut>", self._al_desenfocar_ventana)
        self.pantalla_login()
        self.ventana.mainloop()

    @property
    def pal(self):
        return PALETAS_SALA[self.sala]

    # ---------------------------------------------------------- FONDOS ANIMADOS TEMÁTICOS
    def _poblar_fondo_exterior(self, canvas, sala):
        canvas.delete("ext_bg")
        canvas.delete("ext_part")
        self.ext_particulas = []
        w = max(px(640), canvas.winfo_width())
        h = max(px(540), canvas.winfo_height())
        p = PALETAS_SALA[sala]
        img = crear_fondo_tablero(w, h, p["EXT_A"], p["EXT_B"], p["EXT_GRID"], celda_dp=38)
        canvas._img_ext = img
        canvas.create_image(0, 0, image=img, anchor="nw", tags="ext_bg")
        canvas.tag_lower("ext_bg")

        rng = random.Random(hash(sala) & 0xFFFF)
        sprites = p["EXT_SPRITES"]
        modo = p["MODO_ANIM"]
        for i in range(18):
            sp = sprites[i % len(sprites)]
            es_grande = sp.startswith("globo_") or sp in ("gamepad", "corchea", "doble_nota", "vinilo", "trofeo")
            tam = rng.choice((46, 54, 62)) if es_grande else rng.choice((30, 36, 42))
            img_sp = crear_sprite(sp, p["BORDE"], tam)
            x = rng.uniform(px(28), max(px(60), w - px(28)))
            y = rng.uniform(px(28), max(px(60), h - px(28)))
            item = canvas.create_image(x, y, image=img_sp, tags="ext_part")
            vx = rng.choice((-1, 1)) * rng.uniform(0.4, 0.9)
            vy = rng.uniform(0.7, 1.4) if modo == "subir" else rng.choice((-1, 1)) * rng.uniform(0.5, 1.0)
            self.ext_particulas.append(dict(
                item=item, img=img_sp, x=x, y=y, vx=vx, vy=vy,
                fase=rng.uniform(0, 6.28), vel=rng.uniform(0.03, 0.06),
                amp=rng.uniform(0.4, 1.0), tam=px(tam), modo=modo, sp=sp,
            ))

    def _poblar_fondo_chat(self, canvas, sala):
        canvas.delete("chat_bg")
        canvas.delete("chat_part")
        self.chat_particulas = []
        w = max(px(460), canvas.winfo_width())
        h = max(px(360), canvas.winfo_height())
        p = PALETAS_SALA[sala]
        img = crear_fondo_tablero(w, h, p["CHAT_A"], p["CHAT_B"], p["CHAT_GRID"], celda_dp=34)
        canvas._img_chat_bg = img
        top_y = canvas.canvasy(0)
        canvas.create_image(0, top_y, image=img, anchor="nw", tags="chat_bg")
        canvas.tag_lower("chat_bg")

        rng = random.Random((hash(sala) + 99) & 0xFFFF)
        sprites = p["SPRITES"]
        modo = p["MODO_ANIM"]
        for i in range(14):
            sp = sprites[i % len(sprites)]
            es_grande = sp.startswith("globo_") or sp in ("gamepad", "corchea", "doble_nota", "vinilo", "trofeo")
            tam = rng.choice((42, 50, 58)) if es_grande else rng.choice((28, 34, 38))
            img_sp = crear_sprite(sp, p["BORDE"], tam)
            xr = rng.uniform(0.06, 0.94)
            yr = rng.uniform(0.06, 0.94)
            x = xr * w
            y = top_y + yr * h
            item = canvas.create_image(x, y, image=img_sp, tags="chat_part")
            vx = rng.choice((-1, 1)) * rng.uniform(0.0008, 0.0018)
            vy = rng.uniform(0.0018, 0.0036) if modo == "subir" else rng.choice((-1, 1)) * rng.uniform(0.0010, 0.0022)
            self.chat_particulas.append(dict(
                item=item, img=img_sp, xr=xr, yr=yr, vx=vx, vy=vy,
                fase=rng.uniform(0, 6.28), vel=rng.uniform(0.04, 0.07),
                amp=rng.uniform(0.006, 0.015), modo=modo, sp=sp,
            ))
        canvas.tag_lower("chat_part")
        canvas.tag_lower("chat_bg")

    def _sincronizar_fondo_chat(self):
        if not hasattr(self, "chat_canvas") or not self.chat_canvas.winfo_exists():
            return
        c = self.chat_canvas
        top_y = c.canvasy(0)
        w = max(px(400), c.winfo_width())
        h = max(px(300), c.winfo_height())
        c.coords("chat_bg", 0, top_y)
        for pt in self.chat_particulas:
            sway = math.sin(pt["fase"]) * pt["amp"] * w if pt["modo"] in ("subir", "flotar") else 0
            c.coords(pt["item"], pt["xr"] * w + sway, top_y + pt["yr"] * h)

    def _iniciar_animacion(self):
        self._detener_animacion()
        self._animar_frame()

    def _detener_animacion(self):
        if self.anim_job is not None:
            try:
                self.ventana.after_cancel(self.anim_job)
            except tk.TclError:
                pass
            self.anim_job = None

    def _animar_frame(self):
        if self.cerrando:
            return
        try:
            canvas_ext = getattr(self, "canvas_ext", None)
            if canvas_ext is not None and canvas_ext.winfo_exists():
                ew = max(px(400), canvas_ext.winfo_width())
                eh = max(px(300), canvas_ext.winfo_height())
                for pt in self.ext_particulas:
                    pt["fase"] += pt["vel"]
                    m = pt["tam"] * 0.6
                    if pt["modo"] == "subir":
                        pt["y"] -= pt["vy"]
                        pt["x"] += math.sin(pt["fase"]) * pt["amp"]
                        if pt["y"] < -m:
                            pt["y"] = eh + m
                            pt["x"] = random.uniform(m, max(m + 1, ew - m))
                    elif pt["modo"] == "flotar":
                        pt["y"] -= pt["vy"] * 0.75
                        pt["x"] += pt["vx"] * 0.55 + math.sin(pt["fase"]) * 0.35
                        if pt["y"] < -m:
                            pt["y"] = eh + m
                        elif pt["y"] > eh + m:
                            pt["y"] = -m
                        if pt["x"] < -m:
                            pt["x"] = ew + m
                        elif pt["x"] > ew + m:
                            pt["x"] = -m
                    else:  # rebotar
                        pt["x"] += pt["vx"]
                        pt["y"] += pt["vy"]
                        if pt["x"] < m or pt["x"] > ew - m:
                            pt["vx"] *= -1
                            pt["x"] = max(m, min(ew - m, pt["x"]))
                        if pt["y"] < m or pt["y"] > eh - m:
                            pt["vy"] *= -1
                            pt["y"] = max(m, min(eh - m, pt["y"]))
                    canvas_ext.coords(pt["item"], pt["x"], pt["y"])

            chat_c = getattr(self, "chat_canvas", None)
            if chat_c is not None and chat_c.winfo_exists():
                for pt in self.chat_particulas:
                    pt["fase"] += pt["vel"]
                    if pt["modo"] == "subir":
                        pt["yr"] -= pt["vy"]
                        if pt["yr"] < -0.10:
                            pt["yr"] = 1.10
                            pt["xr"] = random.uniform(0.06, 0.94)
                    elif pt["modo"] == "flotar":
                        pt["yr"] -= pt["vy"] * 0.8
                        pt["xr"] += pt["vx"] * 0.6
                        if pt["yr"] < -0.10:
                            pt["yr"] = 1.10
                        elif pt["yr"] > 1.10:
                            pt["yr"] = -0.10
                        if pt["xr"] < -0.06:
                            pt["xr"] = 1.06
                        elif pt["xr"] > 1.06:
                            pt["xr"] = -0.06
                    else:  # rebotar
                        pt["xr"] += pt["vx"]
                        pt["yr"] += pt["vy"]
                        if pt["xr"] < 0.05 or pt["xr"] > 0.95:
                            pt["vx"] *= -1
                            pt["xr"] = max(0.05, min(0.95, pt["xr"]))
                        if pt["yr"] < 0.06 or pt["yr"] > 0.94:
                            pt["vy"] *= -1
                            pt["yr"] = max(0.06, min(0.94, pt["yr"]))
                self._sincronizar_fondo_chat()
        except tk.TclError:
            return
        self.anim_job = self.ventana.after(33, self._animar_frame)

    # ---------------------------------------------------------- BARRA TÍTULO RETRO
    def _construir_barra_titulo(self, padre, sala):
        p = PALETAS_SALA[sala]
        barra = tk.Frame(padre, bg=p["BARRA_TITULO"], padx=px(10), pady=px(7))
        barra.pack(fill="x")

        izq = tk.Frame(barra, bg=p["BARRA_TITULO"])
        izq.pack(side="left")
        lbl_sp1 = tk.Label(izq, bg=p["BARRA_TITULO"], image=crear_sprite("estrella", p["BORDE"], 18))
        lbl_sp1.pack(side="left", padx=(0, px(4)))
        lbl_sp2 = tk.Label(izq, bg=p["BARRA_TITULO"], image=crear_sprite(p["SPRITES"][0], p["BORDE"], 20))
        lbl_sp2.pack(side="left", padx=(0, px(8)))
        lbl_tit = tk.Label(izq, text=p["EXE"], bg=p["BARRA_TITULO"], fg=p["TEXTO"],
                           font=(FUENTE, 12, "bold"))
        lbl_tit.pack(side="left")

        der = tk.Frame(barra, bg=p["BARRA_TITULO"])
        der.pack(side="right")
        estilo = dict(
            fuente=(FUENTE, 10, "bold"), fg=p["TEXTO"], ancho_dp=28, alto_dp=24,
            radio_dp=6, grosor_dp=2, pad_dp=2, hover=p["VENTANA"],
        )
        btn_x = BotonCute(der, p["BARRA_TITULO"], p["BOTON_SUAVE"], p["BORDE"], "×", comando=self.cerrar, **estilo)
        btn_x.pack(side="right")
        btn_max = BotonCute(der, p["BARRA_TITULO"], p["BOTON_SUAVE"], p["BORDE"], "□",
                            comando=self._alternar_maximizar, **estilo)
        btn_max.pack(side="right", padx=(0, px(4)))
        btn_min = BotonCute(der, p["BARRA_TITULO"], p["BOTON_SUAVE"], p["BORDE"], "_",
                            comando=self.ventana.iconify, **estilo)
        btn_min.pack(side="right", padx=(0, px(4)))

        sep = tk.Frame(padre, bg=p["BORDE"], height=max(1, px(2)))
        sep.pack(fill="x")
        return dict(barra=barra, izq=izq, der=der, sp1=lbl_sp1, sp2=lbl_sp2,
                    titulo=lbl_tit, btn_x=btn_x, btn_max=btn_max, btn_min=btn_min, sep=sep)

    def _alternar_maximizar(self):
        self.maximizada = not self.maximizada
        if sys.platform == "win32":
            self.ventana.state("zoomed" if self.maximizada else "normal")
        else:
            self.ventana.attributes("-zoomed", self.maximizada)

    # ---------------------------------------------------------- NOTIFICACIONES Y FOCO
    def _al_enfocar_ventana(self, e=None):
        self.en_primer_plano = True
        self.pendientes_titulo = 0
        self._detener_parpadeo()
        if hasattr(self, "win_frame"):
            self.ventana.title(f"BITSPACE · {self.pal['EXE']} ({self.nombre})")

    def _al_desenfocar_ventana(self, e=None):
        try:
            if self.ventana.focus_displayof() is None:
                self.en_primer_plano = False
        except tk.TclError:
            self.en_primer_plano = False

    def _detener_parpadeo(self):
        if self._parpadeo_job is not None:
            try:
                self.ventana.after_cancel(self._parpadeo_job)
            except tk.TclError:
                pass
            self._parpadeo_job = None

    def _parpadear_titulo(self):
        if self.cerrando or self.en_primer_plano or self.pendientes_titulo <= 0:
            self._parpadeo_job = None
            return
        self._parpadeo_estado = not self._parpadeo_estado
        p = self.pal
        if self._parpadeo_estado:
            txt = f"💬 ({self.pendientes_titulo}) Nuevo mensaje — {p['EXE']}"
        else:
            txt = f"BITSPACE · {p['EXE']} ({self.nombre})"
        self.ventana.title(txt)
        self._parpadeo_job = self.ventana.after(700, self._parpadear_titulo)

    def _reproducir_notificacion(self):
        ahora = time.time()
        if ahora - self._ultimo_sonido < 0.7:
            return
        self._ultimo_sonido = ahora
        threading.Thread(target=self._sonido_worker, daemon=True).start()

    def _sonido_worker(self):
        try:
            if winsound:
                if self.musica.activa:
                    winsound.MessageBeep(winsound.MB_OK)
                else:
                    ruta = asegurar_sonido_notif()
                    winsound.PlaySound(ruta, winsound.SND_FILENAME | winsound.SND_ASYNC)
                return
            ruta = asegurar_sonido_notif()
            cmd = next(
                (c for c in (["afplay"], ["paplay"], ["aplay", "-q"],
                             ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"])
                 if shutil.which(c[0])),
                None,
            )
            if cmd:
                subprocess.Popen(cmd + [ruta], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass

    # ---------------------------------------------------------- PANTALLA LOGIN
    def pantalla_login(self):
        self.sala = "Fiesta"
        self.ventana.geometry(f"{px(740)}x{px(640)}")
        self.ventana.minsize(px(640), px(580))

        self.canvas_ext = tk.Canvas(self.ventana, highlightthickness=0, bd=0)
        self.canvas_ext.pack(fill="both", expand=True)
        self._login_ext_job = None
        self.canvas_ext.bind("<Configure>", self._reponer_ext_login)

        p = self.pal
        self.card_login = MarcoVentana(
            self.canvas_ext, p["EXT_A"], p["VENTANA"], p["BORDE"], p["SOMBRA"],
            grosor_dp=2, radio_dp=16, ajustar="todo",
        )
        self.card_login.place(relx=0.5, rely=0.5, anchor="center")

        self.login_tbar = self._construir_barra_titulo(self.card_login.interior, self.sala)
        self.login_tbar["titulo"].config(text="BITSPACE · login.exe")

        self.login_body = tk.Frame(self.card_login.interior, bg=p["VENTANA"], padx=px(24), pady=px(18))
        self.login_body.pack()

        self.login_user_row = tk.Frame(self.login_body, bg=p["VENTANA"])
        self.login_user_row.pack(fill="x", pady=(0, px(14)))

        self.av_login = tk.Label(self.login_user_row, bg=p["VENTANA"])
        self.av_login.pack(side="left", padx=(0, px(14)))

        self.login_name_col = tk.Frame(self.login_user_row, bg=p["VENTANA"])
        self.login_name_col.pack(side="left", fill="x", expand=True)
        self.lbl_nick = tk.Label(
            self.login_name_col, text="Tu nombre / apodo", bg=p["VENTANA"], fg=p["TEXTO"],
            font=(FUENTE, 10, "bold"),
        )
        self.lbl_nick.pack(anchor="w", pady=(0, px(4)))

        self.var_nombre = tk.StringVar()
        self.var_nombre.trace_add("write", lambda *a: self._refrescar_avatar_login())
        self.input_nombre = EntradaCute(
            self.login_name_col, p["VENTANA"], p["INPUT_BG"], p["BORDE"], p["ACENTO"],
            p["TEXTO"], p["MUTED"], (FUENTE, 12), alto_dp=42, radio_dp=10, var=self.var_nombre,
        )
        self.input_nombre.pack(fill="x")
        self.entry_nombre = self.input_nombre.entry
        self.entry_nombre.bind("<Return>", lambda e: self.conectar())
        self.entry_nombre.focus_set()

        self.lbl_salas = tk.Label(
            self.login_body, text="Elige tu sala temática", bg=p["VENTANA"], fg=p["TEXTO"],
            font=(FUENTE, 10, "bold"),
        )
        self.lbl_salas.pack(anchor="w", pady=(0, px(8)))

        self.fila_tarjetas = tk.Frame(self.login_body, bg=p["VENTANA"])
        self.fila_tarjetas.pack(pady=(0, px(16)))
        self.tarjetas = {}
        for i, sala in enumerate(SALAS_ORDEN):
            t = TarjetaSalaCute(self.fila_tarjetas, p["VENTANA"], sala, self.elegir_sala_login)
            t.grid(row=0, column=i, padx=(0 if i == 0 else px(6), 0 if i == 2 else px(6)))
            self.tarjetas[sala] = t

        self.fila_srv = tk.Frame(self.login_body, bg=p["VENTANA"])
        self.fila_srv.pack(fill="x", pady=(0, px(16)))
        self.lbl_srv = tk.Label(
            self.fila_srv, text="Servidor:", bg=p["VENTANA"], fg=p["MUTED"], font=(FUENTE, 9, "bold"),
        )
        self.lbl_srv.pack(side="left", padx=(0, px(8)))

        self.var_host = tk.StringVar(value=HOST)
        self.input_host = EntradaCute(
            self.fila_srv, p["VENTANA"], p["INPUT_BG"], p["BORDE"], p["ACENTO"],
            p["TEXTO"], p["MUTED"], (FUENTE_MONO, 10), alto_dp=34, radio_dp=8, var=self.var_host, ancho_dp=170,
        )
        self.input_host.pack(side="left", fill="x", expand=True, padx=(0, px(8)))
        self.input_host.entry.bind("<Return>", lambda e: self.conectar())

        self.var_puerto = tk.StringVar(value=str(PORT))
        self.input_puerto = EntradaCute(
            self.fila_srv, p["VENTANA"], p["INPUT_BG"], p["BORDE"], p["ACENTO"],
            p["TEXTO"], p["MUTED"], (FUENTE_MONO, 10), alto_dp=34, radio_dp=8, var=self.var_puerto, ancho_dp=88,
        )
        self.input_puerto.pack(side="left")
        self.input_puerto.entry.bind("<Return>", lambda e: self.conectar())

        self.btn_entrar = BotonCute(
            self.login_body, p["VENTANA"], p["BOTON"], p["BORDE"], texto="Entrar a Fiesta.exe  →",
            fuente=(FUENTE, 11, "bold"), fg=p["BOTON_TXT"], comando=self.conectar,
            alto_dp=42, radio_dp=12, grosor_dp=2, hover=p["BOTON_HOVER"], sombra=p["SOMBRA"],
        )
        self.btn_entrar.pack(fill="x")

        self.elegir_sala_login("Fiesta")
        self._iniciar_animacion()

    def _reponer_ext_login(self, e):
        if self._login_ext_job:
            self.ventana.after_cancel(self._login_ext_job)
        self._login_ext_job = self.ventana.after(40, lambda: self._poblar_fondo_exterior(self.canvas_ext, self.sala))

    def _refrescar_avatar_login(self):
        nombre = self.var_nombre.get().strip()
        self.av_login.configure(
            image=avatar_imagen(nombre, 54, self.pal["BORDE"]),
            bg=self.pal["VENTANA"],
        )

    def elegir_sala_login(self, sala):
        self.sala = sala
        p = self.pal
        self._poblar_fondo_exterior(self.canvas_ext, sala)
        aplicar_barra_os(self.ventana, p["EXT_A"], p["TEXTO"])

        self.card_login.pintar(fondo=p["EXT_A"], relleno=p["VENTANA"], borde=p["BORDE"], sombra=p["SOMBRA"])
        tb = self.login_tbar
        for w in (tb["barra"], tb["izq"], tb["der"]):
            w.configure(bg=p["BARRA_TITULO"])
        tb["sp1"].configure(bg=p["BARRA_TITULO"], image=crear_sprite("estrella", p["BORDE"], 18))
        tb["sp2"].configure(bg=p["BARRA_TITULO"], image=crear_sprite(p["SPRITES"][0], p["BORDE"], 20))
        tb["titulo"].configure(bg=p["BARRA_TITULO"], fg=p["TEXTO"], text=f"BITSPACE · {p['EXE']}")
        tb["sep"].configure(bg=p["BORDE"])
        for b in (tb["btn_x"], tb["btn_max"], tb["btn_min"]):
            b.pintar(fondo=p["BARRA_TITULO"], relleno=p["BOTON_SUAVE"], borde=p["BORDE"],
                     fg=p["TEXTO"], hover=p["VENTANA"])

        for w in (self.login_body, self.login_user_row, self.login_name_col, self.fila_tarjetas, self.fila_srv):
            w.configure(bg=p["VENTANA"])
        self.lbl_nick.configure(bg=p["VENTANA"], fg=p["TEXTO"])
        self.lbl_salas.configure(bg=p["VENTANA"], fg=p["TEXTO"])
        self.lbl_srv.configure(bg=p["VENTANA"], fg=p["MUTED"])

        for inp in (self.input_nombre, self.input_host, self.input_puerto):
            inp.pintar(fondo=p["VENTANA"], relleno=p["INPUT_BG"], borde=p["BORDE"],
                       borde_foco=p["ACENTO"], texto_color=p["TEXTO"], muted_color=p["MUTED"])

        for s, tar in self.tarjetas.items():
            tar.actualizar(p["VENTANA"], s == sala)

        self.btn_entrar.pintar(
            fondo=p["VENTANA"], relleno=p["BOTON"], borde=p["BORDE"],
            hover=p["BOTON_HOVER"], fg=p["BOTON_TXT"], sombra=p["SOMBRA"],
            texto=f"Entrar a {p['EXE']}  →",
        )
        self._refrescar_avatar_login()

    def conectar(self):
        host = self.var_host.get().strip()
        nombre = self.var_nombre.get().strip()
        sala = self.sala
        try:
            puerto = int(self.var_puerto.get())
        except ValueError:
            messagebox.showerror("Error", "El puerto debe ser un número entero.")
            return
        if not nombre or len(nombre) > 20 or any(ch in nombre for ch in (":", "|", ",")):
            messagebox.showerror(
                "Nombre inválido",
                "Escribe un nombre de hasta 20 caracteres, sin «:», «|» ni «,».",
            )
            self.entry_nombre.focus_set()
            return

        sock = None
        try:
            sock = socket.create_connection((host, puerto), timeout=5)
            sock.sendall(f"{nombre}|{sala}\n".encode("utf-8"))
            archivo = sock.makefile("r", encoding="utf-8", newline="\n")
            respuesta = archivo.readline().strip()
        except OSError as e:
            if sock:
                sock.close()
            messagebox.showerror(
                "Error de conexión",
                f"No se pudo conectar a {host}:{puerto}\n{e}\n\n"
                "Revisa que el servidor esté ejecutándose y que la IP y el puerto sean correctos.",
            )
            return

        if not respuesta.startswith("OK|"):
            sock.close()
            motivo = respuesta.split("|", 1)[1] if respuesta.startswith("ERROR|") else "Respuesta inesperada del servidor."
            messagebox.showerror("No se pudo entrar", motivo)
            return

        sock.settimeout(None)
        self.sock = sock
        self.nombre = nombre
        self.sala = sala
        self.usuarios_sala = [nombre]
        self.host_actual = host
        self.puerto_actual = puerto
        threading.Thread(target=self.recibir, args=(archivo,), daemon=True).start()
        self._detener_animacion()
        self.canvas_ext.destroy()
        self.pantalla_chat()
        self.ventana.after(60, self.procesar_cola)

    # ---------------------------------------------------------- PANTALLA DE SALA
    def pantalla_chat(self):
        self.ventana.geometry(f"{px(960)}x{px(750)}")
        self.ventana.minsize(px(680), px(580))

        self.canvas_ext = tk.Canvas(self.ventana, highlightthickness=0, bd=0)
        self.canvas_ext.pack(fill="both", expand=True)
        self._ext_cfg_job = None
        self.canvas_ext.bind("<Configure>", self._reponer_ext_chat)

        p = self.pal
        self.win_frame = MarcoVentana(
            self.canvas_ext, p["EXT_A"], p["VENTANA"], p["BORDE"], p["SOMBRA"],
            grosor_dp=2, radio_dp=16,
        )
        self.win_frame.place(relx=0.5, rely=0.5, relwidth=0.86, relheight=0.89, anchor="center")

        self.chat_tbar = self._construir_barra_titulo(self.win_frame.interior, self.sala)

        # --- Sub-barra con accesos, contador "N en línea" y botones de sala / música / ayuda
        self.subbarra = tk.Frame(self.win_frame.interior, bg=p["SUBBARRA"], padx=px(10), pady=px(5))
        self.subbarra.pack(fill="x")

        self.sub_izq = tk.Frame(self.subbarra, bg=p["SUBBARRA"])
        self.sub_izq.pack(side="left")

        self.btn_sub_emoji = BotonCute(
            self.sub_izq, p["SUBBARRA"], p["SUBBARRA"], p["SUBBARRA"],
            comando=self.abrir_emojis, ancho_dp=26, alto_dp=26, radio_dp=6,
            grosor_dp=0, pad_dp=2, hover=p["VENTANA"],
        )
        self.btn_sub_emoji.pack(side="left", padx=(0, px(2)))

        self.btn_sub_corazon = BotonCute(
            self.sub_izq, p["SUBBARRA"], p["SUBBARRA"], p["SUBBARRA"],
            comando=lambda: self.entrada_box.insertar("💖" if EMOJIS else "<3"),
            ancho_dp=26, alto_dp=26, radio_dp=6, grosor_dp=0, pad_dp=2, hover=p["VENTANA"],
        )
        self.btn_sub_corazon.pack(side="left", padx=(0, px(2)))

        self.btn_sub_estrella = BotonCute(
            self.sub_izq, p["SUBBARRA"], p["SUBBARRA"], p["SUBBARRA"],
            comando=lambda: self.entrada_box.insertar("✨" if EMOJIS else "*"),
            ancho_dp=26, alto_dp=26, radio_dp=6, grosor_dp=0, pad_dp=2, hover=p["VENTANA"],
        )
        self.btn_sub_estrella.pack(side="left", padx=(0, px(8)))

        self.lbl_estado_sala = tk.Label(
            self.sub_izq, text="", bg=p["SUBBARRA"], fg=p["TEXTO"], font=(FUENTE, 9, "bold"),
        )
        self.lbl_estado_sala.pack(side="left")

        self.sub_der = tk.Frame(self.subbarra, bg=p["SUBBARRA"])
        self.sub_der.pack(side="right")

        self.btn_salas = BotonCute(
            self.sub_der, p["SUBBARRA"], p["BOTON_SUAVE"], p["BORDE"],
            texto="⇄ Salas", fuente=(FUENTE, 9, "bold"), fg=p["TEXTO"],
            comando=self.dialogo_cambiar, alto_dp=26, radio_dp=8, grosor_dp=1,
            pad_dp=10, hover=p["VENTANA"],
        )
        self.btn_salas.pack(side="right")

        self.btn_usuarios = BotonCute(
            self.sub_der, p["SUBBARRA"], p["BOTON_SUAVE"], p["BORDE"],
            texto="1 en línea", fuente=(FUENTE, 9, "bold"), fg=p["TEXTO"],
            comando=self.alternar_panel_usuarios, alto_dp=26, radio_dp=8, grosor_dp=1,
            pad_dp=9, hover=p["VENTANA"],
        )
        self.btn_usuarios.pack(side="right", padx=(0, px(5)))

        self.btn_musica = BotonCute(
            self.sub_der, p["SUBBARRA"], p["BOTON_SUAVE"], p["BORDE"],
            texto="♪ Audio: ON", fuente=(FUENTE, 9, "bold"), fg=p["TEXTO"],
            comando=self.alternar_musica, alto_dp=26, radio_dp=8, grosor_dp=1,
            pad_dp=10, hover=p["VENTANA"],
        )

        self.btn_ayuda = BotonCute(
            self.sub_der, p["SUBBARRA"], p["BOTON_SUAVE"], p["BORDE"],
            texto="?", fuente=(FUENTE, 9, "bold"), fg=p["TEXTO"],
            comando=self.mostrar_ayuda, ancho_dp=26, alto_dp=26, radio_dp=8,
            grosor_dp=1, pad_dp=2, hover=p["VENTANA"],
        )
        self.btn_ayuda.pack(side="right", padx=(0, px(5)))

        self.sep_sub = tk.Frame(self.win_frame.interior, bg=p["BORDE"], height=max(1, px(2)))
        self.sep_sub.pack(fill="x")

        # --- Barra inferior (composer + barra "Está escribiendo...")
        self.composer_bar = tk.Frame(self.win_frame.interior, bg=p["VENTANA"], padx=px(12), pady=px(10))
        self.composer_bar.pack(side="bottom", fill="x")

        self.entrada_box = EntradaCute(
            self.composer_bar, p["VENTANA"], p["INPUT_BG"], p["BORDE"], p["ACENTO"],
            p["TEXTO"], p["MUTED"], (FUENTE, 11), alto_dp=40, radio_dp=10,
            placeholder="Escribe un mensaje...",
        )
        self.entrada_box.pack(side="left", fill="x", expand=True, padx=(0, px(6)))
        self.entrada = self.entrada_box.entry
        self.entrada.bind("<Return>", lambda e: self.enviar())
        self.entrada.bind("<KeyRelease>", self._al_teclear)

        if EMOJIS:
            self.btn_emoji = BotonCute(
                self.composer_bar, p["VENTANA"], p["BOTON_SUAVE"], p["BORDE"],
                comando=self.abrir_emojis, ancho_dp=38, alto_dp=38, radio_dp=10,
                grosor_dp=2, pad_dp=4, hover=p["SUBBARRA"],
            )
            self.btn_emoji.pack(side="left", padx=(0, px(5)))

        self.btn_heart = BotonCute(
            self.composer_bar, p["VENTANA"], p["BOTON_SUAVE"], p["BORDE"],
            comando=lambda: self.entrada_box.insertar("💖" if EMOJIS else "<3"),
            ancho_dp=38, alto_dp=38, radio_dp=10, grosor_dp=2, pad_dp=4, hover=p["SUBBARRA"],
        )
        self.btn_heart.pack(side="left", padx=(0, px(6)))

        self.btn_enviar = BotonCute(
            self.composer_bar, p["VENTANA"], p["BOTON"], p["BORDE"],
            texto="Enviar", fuente=(FUENTE, 10, "bold"), fg=p["BOTON_TXT"],
            comando=self.enviar, alto_dp=38, radio_dp=10, grosor_dp=2,
            pad_dp=16, hover=p["BOTON_HOVER"], sombra=p["SOMBRA"],
        )
        self.btn_enviar.pack(side="left")

        self.sep_comp = tk.Frame(self.win_frame.interior, bg=p["BORDE"], height=max(1, px(2)))
        self.sep_comp.pack(side="bottom", fill="x")

        self.typing_bar = tk.Frame(self.win_frame.interior, bg=p["VENTANA"], padx=px(14), pady=px(2))
        self.typing_bar.pack(side="bottom", fill="x")
        self.lbl_typing = tk.Label(
            self.typing_bar, text="", bg=p["VENTANA"], fg=p["MUTED"],
            font=(FUENTE, 8, "italic"), anchor="w",
        )
        self.lbl_typing.pack(fill="x")

        # --- Área central: chat temático + panel lateral de usuarios conectados
        self.chat_wrap = tk.Frame(self.win_frame.interior, bg=p["VENTANA"], padx=px(10), pady=px(6))
        self.chat_wrap.pack(fill="both", expand=True)

        self.panel_usuarios = MarcoVentana(
            self.chat_wrap, p["VENTANA"], p["SUBBARRA"], p["BORDE"], p["SOMBRA"],
            grosor_dp=2, radio_dp=12,
        )
        self.panel_usuarios.configure(width=px(178))
        self.panel_usuarios.pack(side="right", fill="y", padx=(px(8), 0))
        self.panel_usuarios.pack_propagate(False)

        self.lbl_titulo_usuarios = tk.Label(
            self.panel_usuarios.interior, text="Conectados (1)", bg=p["SUBBARRA"],
            fg=p["TEXTO"], font=(FUENTE, 9, "bold"), padx=px(8), pady=px(8), anchor="w",
        )
        self.lbl_titulo_usuarios.pack(fill="x")
        self.sep_usuarios = tk.Frame(self.panel_usuarios.interior, bg=p["BORDE"], height=max(1, px(1)))
        self.sep_usuarios.pack(fill="x", padx=px(6))

        self.lista_usuarios_frame = tk.Frame(self.panel_usuarios.interior, bg=p["SUBBARRA"], padx=px(6), pady=px(6))
        self.lista_usuarios_frame.pack(fill="both", expand=True)

        self.chat_frame = MarcoVentana(
            self.chat_wrap, p["VENTANA"], p["CHAT_A"], p["BORDE"], p["SOMBRA"],
            grosor_dp=2, radio_dp=12,
        )
        self.chat_frame.pack(side="left", fill="both", expand=True)

        self.chat_canvas = tk.Canvas(
            self.chat_frame.interior, bg=p["CHAT_A"], highlightthickness=0, bd=0,
        )
        self.scrollbar = ScrollbarCute(
            self.chat_frame.interior, p["CHAT_A"], p["BOTON"], p["BOTON_HOVER"], p["BORDE"],
            self.chat_canvas.yview,
        )
        self.chat_canvas.configure(yscrollcommand=self._al_scroll)
        self.scrollbar.pack(side="right", fill="y", padx=(px(2), px(2)), pady=px(2))
        self.chat_canvas.pack(side="left", fill="both", expand=True)

        self.btn_nuevos = BotonCute(
            self.chat_canvas, p["CHAT_A"], p["BOTON"], p["BORDE"],
            texto="↓ mensajes nuevos", fuente=(FUENTE, 9, "bold"), fg=p["BOTON_TXT"],
            comando=self.ir_al_final, alto_dp=30, radio_dp=14, grosor_dp=2,
            pad_dp=12, hover=p["BOTON_HOVER"], sombra=p["SOMBRA"],
        )

        self._chat_cfg_job = None
        self.chat_canvas.bind("<Configure>", self._reponer_chat)
        self.chat_canvas.bind("<MouseWheel>", self._rueda_raton)
        self.chat_canvas.bind("<Button-4>", lambda e: self.chat_canvas.yview_scroll(-2, "units"))
        self.chat_canvas.bind("<Button-5>", lambda e: self.chat_canvas.yview_scroll(2, "units"))

        self.aplicar_tema()
        self.entrada.focus_set()
        self._iniciar_animacion()

    # ---------------------------------------------------------- PANEL USUARIOS Y ESCRITURA
    def alternar_panel_usuarios(self):
        self.panel_usuarios_visible = not self.panel_usuarios_visible
        if self.panel_usuarios_visible:
            self.panel_usuarios.pack(side="right", fill="y", padx=(px(8), 0), before=self.chat_frame)
        else:
            self.panel_usuarios.pack_forget()
        self._redibujar_lista_usuarios()

    def _redibujar_lista_usuarios(self):
        if not hasattr(self, "lista_usuarios_frame") or not self.lista_usuarios_frame.winfo_exists():
            return
        p = self.pal
        n = len(self.usuarios_sala)
        txt_cont = f"{n} en línea"
        self.btn_usuarios.pintar(
            fondo=p["SUBBARRA"],
            relleno=p["BOTON"] if self.panel_usuarios_visible else p["BOTON_SUAVE"],
            borde=p["BORDE"],
            fg=p["BOTON_TXT"] if self.panel_usuarios_visible else p["TEXTO"],
            hover=p["BOTON_HOVER"] if self.panel_usuarios_visible else p["VENTANA"],
            texto=txt_cont,
            icono=crear_sprite("usuarios", p["BORDE"], 16),
        )
        self.lbl_titulo_usuarios.configure(
            bg=p["SUBBARRA"], fg=p["TEXTO"], text=f"Conectados ({n})",
        )
        self.sep_usuarios.configure(bg=p["BORDE"])
        self.lista_usuarios_frame.configure(bg=p["SUBBARRA"])

        for w in self.lista_usuarios_frame.winfo_children():
            w.destroy()
        for nombre in self.usuarios_sala:
            fila = tk.Frame(self.lista_usuarios_frame, bg=p["SUBBARRA"], pady=px(3))
            fila.pack(fill="x")
            av = tk.Label(fila, bg=p["SUBBARRA"], image=avatar_imagen(nombre, 26, p["BORDE"]))
            av.pack(side="left", padx=(0, px(6)))
            dot = tk.Label(fila, text="●", bg=p["SUBBARRA"], fg=p["ONLINE"], font=(FUENTE, 7))
            dot.pack(side="left", padx=(0, px(4)))
            etiqueta = f"{nombre} (tú)" if nombre == self.nombre else nombre
            lbl = tk.Label(
                fila, text=etiqueta, bg=p["SUBBARRA"],
                fg=p["ACENTO"] if nombre == self.nombre else p["TEXTO"],
                font=(FUENTE, 9, "bold" if nombre == self.nombre else "normal"),
                anchor="w",
            )
            lbl.pack(side="left", fill="x", expand=True)

    def _al_teclear(self, e):
        if e.keysym in ("Return", "Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R",
                        "Up", "Down", "Left", "Right", "Escape", "Tab"):
            return
        if not self.entrada_box.obtener().strip():
            return
        ahora = time.time()
        if ahora - self._ultimo_typing_enviado >= 2.0:
            self._ultimo_typing_enviado = ahora
            self.enviar_linea("/typing")

    def _registrar_typing(self, autor):
        if not autor or autor == self.nombre:
            return
        self.escribiendo[autor] = time.time() + 3.2
        self._actualizar_label_typing()
        if self._typing_job is None:
            self._typing_job = self.ventana.after(450, self._tick_typing)

    def _tick_typing(self):
        self._typing_job = None
        if self.cerrando:
            return
        ahora = time.time()
        self.escribiendo = {u: exp for u, exp in self.escribiendo.items() if exp > ahora}
        self._typing_puntos = (self._typing_puntos + 1) % 3
        self._actualizar_label_typing()
        if self.escribiendo:
            self._typing_job = self.ventana.after(450, self._tick_typing)

    def _actualizar_label_typing(self):
        if not hasattr(self, "lbl_typing") or not self.lbl_typing.winfo_exists():
            return
        ahora = time.time()
        activos = [u for u, exp in self.escribiendo.items() if exp > ahora]
        if not activos:
            self.lbl_typing.config(text="")
            return
        pts = "." * (self._typing_puntos + 1)
        if len(activos) == 1:
            txt = f"✦ {activos[0]} está escribiendo{pts}"
        elif len(activos) == 2:
            txt = f"✦ {activos[0]} y {activos[1]} están escribiendo{pts}"
        else:
            txt = f"✦ {len(activos)} personas están escribiendo{pts}"
        self.lbl_typing.config(text=txt)

    # ---------------------------------------------------------- SCROLL Y MENSAJES NUEVOS
    def _al_scroll(self, first, last):
        self.scrollbar.set(first, last)
        self._sincronizar_fondo_chat()
        if float(last) >= 0.96 and self.mensajes_no_leidos > 0:
            self.mensajes_no_leidos = 0
            self.btn_nuevos.place_forget()

    def _rueda_raton(self, e):
        self.chat_canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")

    def ir_al_final(self):
        self.mensajes_no_leidos = 0
        self.btn_nuevos.place_forget()
        self.chat_canvas.yview_moveto(1.0)
        self._sincronizar_fondo_chat()

    def _reponer_ext_chat(self, e):
        if self._ext_cfg_job:
            self.ventana.after_cancel(self._ext_cfg_job)
        self._ext_cfg_job = self.ventana.after(40, lambda: self._poblar_fondo_exterior(self.canvas_ext, self.sala))

    def _reponer_chat(self, e):
        if self._chat_cfg_job:
            self.ventana.after_cancel(self._chat_cfg_job)
        self._chat_cfg_job = self.ventana.after(40, self._refrescar_lienzo_chat)

    def _refrescar_lienzo_chat(self):
        self._poblar_fondo_chat(self.chat_canvas, self.sala)
        w = self.chat_canvas.winfo_width()
        if abs(w - self._ultimo_w_chat) >= px(12):
            self._ultimo_w_chat = w
            self._redibujar_todos_mensajes()

    def aplicar_tema(self):
        p = self.pal
        self.pendientes_titulo = 0
        self._detener_parpadeo()
        self.ventana.title(f"BITSPACE · {p['EXE']} ({self.nombre})")
        aplicar_barra_os(self.ventana, p["EXT_A"], p["TEXTO"])

        self._poblar_fondo_exterior(self.canvas_ext, self.sala)
        self.win_frame.pintar(fondo=p["EXT_A"], relleno=p["VENTANA"], borde=p["BORDE"], sombra=p["SOMBRA"])

        tb = self.chat_tbar
        for w in (tb["barra"], tb["izq"], tb["der"]):
            w.configure(bg=p["BARRA_TITULO"])
        tb["sp1"].configure(bg=p["BARRA_TITULO"], image=crear_sprite("estrella", p["BORDE"], 18))
        tb["sp2"].configure(bg=p["BARRA_TITULO"], image=crear_sprite(p["SPRITES"][0], p["BORDE"], 20))
        tb["titulo"].configure(bg=p["BARRA_TITULO"], fg=p["TEXTO"], text=p["EXE"])
        tb["sep"].configure(bg=p["BORDE"])
        for b in (tb["btn_x"], tb["btn_max"], tb["btn_min"]):
            b.pintar(fondo=p["BARRA_TITULO"], relleno=p["BOTON_SUAVE"], borde=p["BORDE"],
                     fg=p["TEXTO"], hover=p["VENTANA"])

        for w in (self.subbarra, self.sub_izq, self.sub_der):
            w.configure(bg=p["SUBBARRA"])
        self.sep_sub.configure(bg=p["BORDE"])
        self.btn_sub_emoji.pintar(
            fondo=p["SUBBARRA"], relleno=p["SUBBARRA"], borde=p["SUBBARRA"], hover=p["VENTANA"],
            icono=crear_sprite("smiley", p["BORDE"], 18),
        )
        self.btn_sub_corazon.pintar(
            fondo=p["SUBBARRA"], relleno=p["SUBBARRA"], borde=p["SUBBARRA"], hover=p["VENTANA"],
            icono=crear_sprite("corazon", p["BORDE"], 18),
        )
        self.btn_sub_estrella.pintar(
            fondo=p["SUBBARRA"], relleno=p["SUBBARRA"], borde=p["SUBBARRA"], hover=p["VENTANA"],
            icono=crear_sprite("estrella", p["BORDE"], 18),
        )
        self.lbl_estado_sala.configure(
            bg=p["SUBBARRA"], fg=p["TEXTO"],
            text=f"Sala: {self.sala}  •  {self.nombre}",
        )
        self.btn_salas.pintar(
            fondo=p["SUBBARRA"], relleno=p["BOTON_SUAVE"], borde=p["BORDE"],
            fg=p["TEXTO"], hover=p["VENTANA"],
        )
        self.btn_ayuda.pintar(
            fondo=p["SUBBARRA"], relleno=p["BOTON_SUAVE"], borde=p["BORDE"],
            fg=p["TEXTO"], hover=p["VENTANA"],
        )
        if self.sala == "Musica":
            self.btn_musica.pack(side="right", padx=(0, px(5)))
            self.actualizar_boton_musica()
        else:
            self.btn_musica.pack_forget()

        self.chat_wrap.configure(bg=p["VENTANA"])
        self.panel_usuarios.pintar(fondo=p["VENTANA"], relleno=p["SUBBARRA"], borde=p["BORDE"], sombra=p["SOMBRA"])
        self._redibujar_lista_usuarios()

        self.chat_frame.pintar(fondo=p["VENTANA"], relleno=p["CHAT_A"], borde=p["BORDE"], sombra=p["SOMBRA"])
        self.chat_canvas.configure(bg=p["CHAT_A"])
        self.scrollbar.pintar(p["CHAT_A"], p["BOTON"], p["BOTON_HOVER"], p["BORDE"])
        self.btn_nuevos.pintar(
            fondo=p["CHAT_A"], relleno=p["BOTON"], borde=p["BORDE"],
            fg=p["BOTON_TXT"], hover=p["BOTON_HOVER"], sombra=p["SOMBRA"],
        )
        self._poblar_fondo_chat(self.chat_canvas, self.sala)
        self._redibujar_todos_mensajes()

        self.typing_bar.configure(bg=p["VENTANA"])
        self.lbl_typing.configure(bg=p["VENTANA"], fg=p["MUTED"])
        self.sep_comp.configure(bg=p["BORDE"])
        self.composer_bar.configure(bg=p["VENTANA"])
        self.entrada_box.pintar(
            fondo=p["VENTANA"], relleno=p["INPUT_BG"], borde=p["BORDE"], borde_foco=p["ACENTO"],
            texto_color=p["TEXTO"], muted_color=p["MUTED"],
            placeholder=f"Escribe un mensaje en {self.sala}...",
        )
        if EMOJIS:
            self.btn_emoji.pintar(
                fondo=p["VENTANA"], relleno=p["BOTON_SUAVE"], borde=p["BORDE"],
                hover=p["SUBBARRA"], icono=crear_sprite("smiley", p["BORDE"], 22),
            )
        self.btn_heart.pintar(
            fondo=p["VENTANA"], relleno=p["BOTON_SUAVE"], borde=p["BORDE"],
            hover=p["SUBBARRA"], icono=crear_sprite("corazon", p["BORDE"], 22),
        )
        self.btn_enviar.pintar(
            fondo=p["VENTANA"], relleno=p["BOTON"], borde=p["BORDE"],
            hover=p["BOTON_HOVER"], fg=p["BOTON_TXT"], sombra=p["SOMBRA"],
        )
        self.actualizar_musica()

    # ---------------------------------------------------------- BURBUJAS DE CHAT
    def _redibujar_todos_mensajes(self):
        self.chat_canvas.delete("msg")
        self.chat_canvas._imgs_msg = []
        self.cursor_y = px(14)
        self._prev_autor = None
        for item in self.mensajes:
            self._pintar_item_mensaje(item)
        self._actualizar_scrollregion()

    def _actualizar_scrollregion(self):
        w = max(px(400), self.chat_canvas.winfo_width())
        h = max(self.cursor_y + px(16), self.chat_canvas.winfo_height())
        self.chat_canvas.configure(scrollregion=(0, 0, w, h))

    def _copiar_texto(self, texto):
        try:
            self.ventana.clipboard_clear()
            self.ventana.clipboard_append(texto)
        except tk.TclError:
            pass

    def _crear_pildora_centrada(self, texto, relleno, borde, fg_texto):
        c = self.chat_canvas
        w_canvas = max(px(240), c.winfo_width() if c.winfo_width() >= px(200) else px(540))
        f = tkfont.Font(family=FUENTE, size=8, weight="bold")
        tw = f.measure(texto) + px(24)
        th = f.metrics("linespace") + px(10)
        img = tk.PhotoImage(width=tw, height=th)
        r = th // 2
        g = max(1, px(1))
        img.put(borde, to=(r, 0, tw - r, th))
        img.put(borde, to=(0, r, tw, th - r))
        img.put(relleno, to=(r, g, tw - r, th - g))
        img.put(relleno, to=(g, r, tw - g, th - r))
        esq = _esquinas(r, g, relleno, borde)
        for ei, ex, ey in ((esq[0], 0, 0), (esq[1], tw - r, 0), (esq[2], 0, th - r), (esq[3], tw - r, th - r)):
            img.tk.call(img.name, "copy", ei.name, "-to", ex, ey, "-compositingrule", "set")
        c._imgs_msg.append(img)
        cx = w_canvas / 2
        c.create_image(cx, self.cursor_y + th / 2, image=img, tags="msg")
        c.create_text(cx, self.cursor_y + th / 2, text=texto, fill=fg_texto,
                      font=(FUENTE, 8, "bold"), tags="msg")
        self.cursor_y += th + px(10)

    def _pintar_item_mensaje(self, item):
        c = self.chat_canvas
        p = self.pal
        w_canvas = c.winfo_width()
        if w_canvas < px(200):
            w_canvas = px(540)
        if not hasattr(c, "_imgs_msg"):
            c._imgs_msg = []

        if item["tipo"] == "dia":
            self._prev_autor = None
            self._crear_pildora_centrada(item["texto"], p["VENTANA"], p["BORDE"], p["TEXTO"])
            return

        if item["tipo"] == "sistema":
            self._prev_autor = None
            txt = f"✦  {item['hora']} · {item['texto']}  ✦"
            self._crear_pildora_centrada(txt, p["SUBBARRA"], p["BORDE"], p["MUTED"])
            return

        if item["tipo"] == "chat":
            autor = item["autor"]
            hora = item["hora"]
            texto = item["texto"]
            es_mio = (autor == self.nombre)
            agrupado = (autor == self._prev_autor)

            av_dp = 42
            av_px = px(av_dp)
            pad_x = px(14)
            cola_w = px(10)
            gap_av = px(8)
            pad_in_x = px(14)
            pad_in_y = px(9)
            hora_corta = hora[:5]

            if not agrupado and self.cursor_y > px(16):
                self.cursor_y += px(4)

            if es_mio:
                max_texto_w = max(px(160), int(w_canvas * 0.68) - (cola_w + 2 * pad_in_x + px(12)))
            else:
                max_texto_w = max(px(160), int(w_canvas * 0.72) - (pad_x + av_px + gap_av + cola_w + 2 * pad_in_x))

            f_autor = tkfont.Font(family=FUENTE, size=9, weight="bold")
            f_hora = tkfont.Font(family=FUENTE_MONO, size=8)

            bx_tmp = c.create_text(
                0, 0, text=texto, font=(FUENTE, 11), width=max_texto_w, anchor="nw", tags="msg",
            )
            bb = c.bbox(bx_tmp)
            txt_w = (bb[2] - bb[0]) if bb else px(40)
            txt_h = (bb[3] - bb[1]) if bb else px(20)
            c.delete(bx_tmp)

            relleno = p["BURBUJA_MIA"] if es_mio else p["BURBUJA_OTRO"]
            txt_col = p["BURBUJA_MIA_TXT"] if es_mio else p["BURBUJA_OTRO_TXT"]
            meta_col = mezclar(txt_col, relleno, 0.25) if es_mio else p["MUTED"]

            encab_h = f_autor.metrics("linespace")
            hora_h = f_hora.metrics("linespace")
            hora_w = f_hora.measure(hora_corta)

            if es_mio:
                misma_linea_hora = (txt_h <= px(26) and (txt_w + px(12) + hora_w) <= max_texto_w)
                cuerpo_w = (txt_w + px(12) + hora_w) if misma_linea_hora else max(txt_w, hora_w)
                cuerpo_h = txt_h if misma_linea_hora else (txt_h + px(3) + hora_h)

                bubble_w = max(px(76), cuerpo_w + 2 * pad_in_x + cola_w + px(4))
                bubble_h = max(px(36), cuerpo_h + 2 * pad_in_y + px(3))

                b_img = burbuja_imagen(
                    bubble_w, bubble_h, px(14), max(2, px(2)), relleno, p["BORDE"], p["SOMBRA"],
                    cola_w, lado="der", con_cola=(not agrupado),
                )
                c._imgs_msg.append(b_img)

                y0 = self.cursor_y
                x_bub = w_canvas - pad_x - bubble_w
                bub_item = c.create_image(x_bub, y0, image=b_img, anchor="nw", tags="msg")

                tx0 = x_bub + pad_in_x
                ty0 = y0 + pad_in_y
                txt_item = c.create_text(
                    tx0, ty0, text=texto, fill=txt_col, font=(FUENTE, 11),
                    width=max_texto_w, anchor="nw", tags="msg",
                )
                hx = x_bub + bubble_w - cola_w - px(3) - pad_in_x
                hy = y0 + bubble_h - px(3) - pad_in_y
                c.create_text(hx, hy, text=hora_corta, fill=meta_col, font=(FUENTE_MONO, 8),
                              anchor="se", tags="msg")

                for tid in (bub_item, txt_item):
                    c.tag_bind(tid, "<Button-3>", lambda e, t=texto: self._copiar_texto(t))

                self.cursor_y += bubble_h + px(5)
                self._prev_autor = autor
                return

            y0 = self.cursor_y
            x_av = pad_x + av_px / 2
            x_bub = pad_x + av_px + gap_av

            if not agrupado:
                av_img = avatar_imagen(autor, av_dp, p["BORDE"])
                c.create_image(x_av, y0 + av_px / 2 + px(2), image=av_img, tags="msg")
                encab_txt = f"{autor}  ·  {hora_corta}"
                encab_w = f_autor.measure(encab_txt)
                bubble_w = max(px(100), max(encab_w, txt_w) + 2 * pad_in_x + cola_w + px(4))
                bubble_h = max(av_px, encab_h + px(3) + txt_h + 2 * pad_in_y + px(3))
                b_img = burbuja_imagen(
                    bubble_w, bubble_h, px(14), max(2, px(2)), relleno, p["BORDE"], p["SOMBRA"],
                    cola_w, lado="izq", con_cola=True,
                )
                c._imgs_msg.append(b_img)
                bub_item = c.create_image(x_bub, y0, image=b_img, anchor="nw", tags="msg")
                tx0 = x_bub + cola_w + pad_in_x
                ty0 = y0 + pad_in_y
                c.create_text(tx0, ty0, text=encab_txt, fill=color_usuario(autor, p["BORDE"]),
                              font=(FUENTE, 9, "bold"), anchor="nw", tags="msg")
                txt_item = c.create_text(
                    tx0, ty0 + encab_h + px(3), text=texto, fill=txt_col, font=(FUENTE, 11),
                    width=max_texto_w, anchor="nw", tags="msg",
                )
                altura_usada = max(av_px, bubble_h)
            else:
                misma_linea_hora = (txt_h <= px(26) and (txt_w + px(12) + hora_w) <= max_texto_w)
                cuerpo_w = (txt_w + px(12) + hora_w) if misma_linea_hora else max(txt_w, hora_w)
                cuerpo_h = txt_h if misma_linea_hora else (txt_h + px(3) + hora_h)

                bubble_w = max(px(80), cuerpo_w + 2 * pad_in_x + cola_w + px(4))
                bubble_h = max(px(36), cuerpo_h + 2 * pad_in_y + px(3))
                b_img = burbuja_imagen(
                    bubble_w, bubble_h, px(14), max(2, px(2)), relleno, p["BORDE"], p["SOMBRA"],
                    cola_w, lado="izq", con_cola=False,
                )
                c._imgs_msg.append(b_img)
                bub_item = c.create_image(x_bub, y0, image=b_img, anchor="nw", tags="msg")
                tx0 = x_bub + cola_w + pad_in_x
                ty0 = y0 + pad_in_y
                txt_item = c.create_text(
                    tx0, ty0, text=texto, fill=txt_col, font=(FUENTE, 11),
                    width=max_texto_w, anchor="nw", tags="msg",
                )
                hx = x_bub + bubble_w - px(3) - pad_in_x
                hy = y0 + bubble_h - px(3) - pad_in_y
                c.create_text(hx, hy, text=hora_corta, fill=meta_col, font=(FUENTE_MONO, 8),
                              anchor="se", tags="msg")
                altura_usada = bubble_h

            for tid in (bub_item, txt_item):
                c.tag_bind(tid, "<Button-3>", lambda e, t=texto: self._copiar_texto(t))

            self.cursor_y += altura_usada + px(5)
            self._prev_autor = autor
            return

        self._prev_autor = None
        f_txt = tkfont.Font(family=FUENTE, size=10)
        c.create_text(px(18), self.cursor_y, text=item["texto"], fill=p["TEXTO"],
                      font=(FUENTE, 10), width=max(px(200), w_canvas - px(40)), anchor="nw", tags="msg")
        self.cursor_y += f_txt.metrics("linespace") + px(8)

    # ---------------------------------------------------------- MÚSICA
    def actualizar_musica(self):
        if self.sala == "Musica" and self.musica_on:
            self.musica.iniciar()
        else:
            self.musica.detener()

    def actualizar_boton_musica(self):
        p = self.pal
        texto = "♪ Audio: ON" if self.musica_on else "🔇 Audio: OFF"
        self.btn_musica.pintar(
            fondo=p["SUBBARRA"],
            relleno=p["BOTON"] if self.musica_on else p["BOTON_SUAVE"],
            borde=p["BORDE"],
            fg=p["BOTON_TXT"] if self.musica_on else p["MUTED"],
            hover=p["BOTON_HOVER"] if self.musica_on else p["VENTANA"],
            texto=texto,
        )

    def alternar_musica(self):
        self.musica_on = not self.musica_on
        self.actualizar_boton_musica()
        self.actualizar_musica()

    # ---------------------------------------------------------- MENSAJES Y DIÁLOGOS
    def mostrar(self, linea):
        en_fondo = self.chat_canvas.yview()[1] >= 0.94
        m = PATRON.match(linea)
        hoy = datetime.now().strftime("%Y-%m-%d")

        if self.ultimo_dia != hoy and ("[SISTEMA]" in linea or m):
            self.ultimo_dia = hoy
            dia_item = dict(tipo="dia", texto="Hoy")
            self.mensajes.append(dia_item)
            self._pintar_item_mensaje(dia_item)

        es_ajeno = False
        if "[SISTEMA]" in linea:
            hora, _, texto = linea.partition(" [SISTEMA] ")
            item = dict(tipo="sistema", hora=hora.strip("[]"), texto=texto)
        elif m:
            hora, autor, texto = m.groups()
            item = dict(tipo="chat", hora=hora, autor=autor, texto=texto)
            if autor in self.escribiendo:
                del self.escribiendo[autor]
                self._actualizar_label_typing()
            if autor == self.nombre:
                en_fondo = True
            else:
                es_ajeno = True
        else:
            item = dict(tipo="plano", texto=linea)

        self.mensajes.append(item)
        self._pintar_item_mensaje(item)
        self._actualizar_scrollregion()

        if en_fondo:
            self.mensajes_no_leidos = 0
            self.btn_nuevos.place_forget()
            self.chat_canvas.yview_moveto(1.0)
            self._sincronizar_fondo_chat()
        elif es_ajeno:
            self.mensajes_no_leidos += 1
            n = self.mensajes_no_leidos
            self.btn_nuevos.pintar(texto=f"↓ {n} mensaje nuevo" if n == 1 else f"↓ {n} mensajes nuevos")
            self.btn_nuevos.place(in_=self.chat_canvas, relx=0.5, rely=1.0, y=-px(12), anchor="s")

        if es_ajeno:
            self._reproducir_notificacion()
            if not self.en_primer_plano:
                self.pendientes_titulo += 1
                if self._parpadeo_job is None:
                    self._parpadear_titulo()

    def enviar(self):
        mensaje = con_emojis(self.entrada_box.obtener().strip())
        if mensaje:
            self.enviar_linea(mensaje)
            self.entrada_box.limpiar()
            self._ultimo_typing_enviado = 0.0

    def abrir_emojis(self):
        win = getattr(self, "ventana_emojis", None)
        try:
            if win is not None and win.winfo_exists():
                win.destroy()
                self.ventana_emojis = None
                return
        except tk.TclError:
            pass

        p = self.pal
        win = tk.Toplevel(self.ventana)
        self.ventana_emojis = win
        win.title("Emojis")
        win.configure(bg=p["VENTANA"])
        win.transient(self.ventana)
        win.resizable(False, False)
        win.bind("<Escape>", lambda e: win.destroy())
        aplicar_barra_os(win, p["VENTANA"], p["TEXTO"])

        barra = tk.Frame(win, bg=p["SUBBARRA"], padx=px(8), pady=px(8))
        barra.pack(fill="x")
        cuadro = tk.Frame(win, bg=p["BOTON_SUAVE"], padx=px(8), pady=px(8))
        cuadro.pack(padx=px(8), pady=px(8))
        pestanas = {}

        def mostrar_categoria(nombre):
            for w in cuadro.winfo_children():
                w.destroy()
            for i, emoji in enumerate(CATEGORIAS_EMOJI[nombre].split()):
                tk.Button(
                    cuadro, text=emoji, font=(FUENTE_EMOJI, 15), width=2,
                    bg=p["BOTON_SUAVE"], fg=p["TEXTO"], activebackground=p["VENTANA"],
                    relief="flat", bd=0, cursor="hand2",
                    command=lambda e=emoji: self.entrada_box.insertar(e),
                ).grid(row=i // 8, column=i % 8, padx=px(1), pady=px(1))
            for n, b in pestanas.items():
                sel = (n == nombre)
                b.config(bg=p["BOTON"] if sel else p["VENTANA"],
                         fg=p["BOTON_TXT"] if sel else p["TEXTO"])

        for nombre in CATEGORIAS_EMOJI:
            b = tk.Button(
                barra, text=nombre, font=(FUENTE, 9, "bold"), relief="flat", bd=0,
                cursor="hand2", padx=px(8), pady=px(4),
                command=lambda n=nombre: mostrar_categoria(n),
            )
            b.pack(side="left", padx=px(2))
            pestanas[nombre] = b

        mostrar_categoria(CATEGORIA_SALA[self.sala])
        win.update_idletasks()
        anchor_btn = getattr(self, "btn_emoji", self.btn_sub_emoji)
        x = anchor_btn.winfo_rootx()
        y = max(0, anchor_btn.winfo_rooty() - win.winfo_reqheight() - px(10))
        win.geometry(f"+{x}+{y}")

    def mostrar_ayuda(self):
        p = self.pal
        dlg = tk.Toplevel(self.ventana)
        dlg.title("Ayuda · " + p["EXE"])
        dlg.configure(bg=p["VENTANA"])
        dlg.transient(self.ventana)
        dlg.resizable(False, False)
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        aplicar_barra_os(dlg, p["VENTANA"], p["TEXTO"])

        cont = tk.Frame(dlg, bg=p["VENTANA"], padx=px(22), pady=px(18))
        cont.pack(fill="both", expand=True)

        tk.Label(cont, text=f"Atajos de {p['EXE']}", bg=p["VENTANA"], fg=p["TEXTO"],
                 font=(FUENTE, 12, "bold")).pack(anchor="w", pady=(0, px(10)))

        filas = [
            ("Enter", "Enviar mensaje"),
            ("Clic derecho", "Copiar el texto de una burbuja"),
            ("N en línea", "Mostrar/ocultar panel lateral de conectados"),
            ("⇄ Salas", "Cambiar entre Fiesta, Juegos y Musica"),
            (":)  ;)  <3  :D", "Emoticonos automáticos al enviar"),
            (":fiesta: :musica: :gol:", "Atajos rápidos temáticos"),
        ]
        for tecla, desc in filas:
            fila = tk.Frame(cont, bg=p["VENTANA"])
            fila.pack(fill="x", pady=px(3))
            tk.Label(fila, text=tecla, bg=p["BOTON_SUAVE"], fg=p["ACENTO"],
                     font=(FUENTE_MONO, 9, "bold"), padx=px(8), pady=px(3)).pack(side="left", padx=(0, px(10)))
            tk.Label(fila, text=desc, bg=p["VENTANA"], fg=p["TEXTO"], font=(FUENTE, 9)).pack(side="left")

        BotonCute(
            cont, p["VENTANA"], p["BOTON"], p["BORDE"], texto="Listo", fuente=(FUENTE, 9, "bold"),
            fg=p["BOTON_TXT"], comando=dlg.destroy, alto_dp=34, radio_dp=10, grosor_dp=2,
            hover=p["BOTON_HOVER"], sombra=p["SOMBRA"],
        ).pack(anchor="e", pady=(px(14), 0))

        dlg.update_idletasks()
        x = self.ventana.winfo_rootx() + (self.ventana.winfo_width() - dlg.winfo_reqwidth()) // 2
        y = self.ventana.winfo_rooty() + (self.ventana.winfo_height() - dlg.winfo_reqheight()) // 2
        dlg.geometry(f"+{max(0, x)}+{max(0, y)}")

    def dialogo_cambiar(self):
        p = self.pal
        dlg = tk.Toplevel(self.ventana)
        dlg.title("Cambiar de sala")
        dlg.configure(bg=p["VENTANA"])
        dlg.transient(self.ventana)
        dlg.resizable(False, False)
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        aplicar_barra_os(dlg, p["VENTANA"], p["TEXTO"])

        tk.Label(dlg, text="¿A qué sala temática quieres ir?", bg=p["VENTANA"], fg=p["TEXTO"],
                 font=(FUENTE, 12, "bold")).pack(padx=px(22), pady=(px(16), px(10)))
        fila = tk.Frame(dlg, bg=p["VENTANA"])
        fila.pack(padx=px(18), pady=(0, px(18)))

        def elegir(sala):
            dlg.destroy()
            if sala != self.sala:
                self.enviar_linea(f"/cambiar:{sala}")

        for i, sala in enumerate(SALAS_ORDEN):
            t = TarjetaSalaCute(fila, p["VENTANA"], sala, elegir)
            t.actualizar(p["VENTANA"], sala == self.sala)
            t.grid(row=0, column=i, padx=px(5))
        try:
            dlg.grab_set()
        except tk.TclError:
            pass

    # ---------------------------------------------------------- RED
    def enviar_linea(self, texto):
        try:
            self.sock.sendall((texto + "\n").encode("utf-8"))
        except OSError:
            self.conexion_perdida()

    def recibir(self, archivo):
        try:
            for linea in archivo:
                self.cola.put(linea.rstrip("\n"))
        except (OSError, ValueError):
            pass
        finally:
            self.cola.put(None)

    def procesar_cola(self):
        if self.cerrando:
            return
        try:
            while True:
                linea = self.cola.get_nowait()
                if linea is None:
                    self.conexion_perdida()
                    return
                if linea.startswith("SALA|"):
                    self.sala = linea.split("|", 1)[1]
                    self.mensajes.clear()
                    self.ultimo_dia = None
                    self._prev_autor = None
                    self.escribiendo.clear()
                    self.mensajes_no_leidos = 0
                    self.btn_nuevos.place_forget()
                    self._actualizar_label_typing()
                    self.chat_canvas.delete("msg")
                    self.cursor_y = px(14)
                    self.aplicar_tema()
                elif linea.startswith("USERS|"):
                    crudo = linea.split("|", 1)[1]
                    self.usuarios_sala = [u for u in crudo.split(",") if u]
                    self.escribiendo = {u: exp for u, exp in self.escribiendo.items() if u in self.usuarios_sala}
                    self._redibujar_lista_usuarios()
                    self._actualizar_label_typing()
                elif linea.startswith("TYPING|"):
                    self._registrar_typing(linea.split("|", 1)[1])
                else:
                    try:
                        self.mostrar(linea)
                    except Exception:
                        traceback.print_exc()
                        self.mensajes.append(dict(tipo="plano", texto=linea))
                        self._redibujar_todos_mensajes()
        except queue.Empty:
            pass
        self.ventana.after(60, self.procesar_cola)

    def conexion_perdida(self):
        if self.cerrando:
            return
        self.cerrando = True
        self._detener_animacion()
        self._detener_parpadeo()
        self.musica.detener()
        messagebox.showwarning("Desconectado", "Se perdió la conexión con el servidor.")
        self.ventana.destroy()

    def cerrar(self):
        self.cerrando = True
        self._detener_animacion()
        self._detener_parpadeo()
        self.musica.detener()
        if self.sock:
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self.sock.close()
        self.ventana.destroy()


if __name__ == "__main__":
    ClienteChat()
