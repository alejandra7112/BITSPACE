"""
Cliente de chat con salas.
"""
import array
import colorsys
import hashlib
import math
import os
import queue
import random
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import tkinter as tk
import wave
from tkinter import messagebox

try:
    import winsound          # solo existe en Windows
except ImportError:
    winsound = None

HOST = "127.0.0.1"      # Cambia por la IP del servidor
PORT = 5000

# Fuente: Consolas le da un aire retro. Si instalas una fuente pixelada en tu equipo
# (por ejemplo «VT323», «Pixelify Sans» o «Press Start 2P»), pon aquí su nombre.
FUENTE = "Consolas"

# Paleta celeste (equivalente a la rosa de la imagen de referencia)
FONDO = "#d4f0fc"      # margen exterior de la ventana
BG = "#c9ecfb"         # cuerpo de la ventana
TITULO = "#4fb4ec"     # barra de título
BARRA = "#a9ddf6"      # barra de menú y barra de herramientas
LIENZO = "#e7f6fe"     # fondo donde se animan los globos / la pelota
PANEL = "#f6fcff"      # zona de mensajes (el «papel» crema)
BORDE = "#2f7bb0"      # contorno grueso de todo
TEXTO = "#24465f"
MUTED = "#5d86a6"
OSCURO = "#12344f"
ACENTO = "#2b8fd6"
HOVER = "#d3eefb"

# Si en tu equipo los emojis salen como cuadros (▯) o el programa falla al mostrarlos,
# cambia esto a False: se usan símbolos simples y se oculta el selector de emojis.
EMOJIS = True
FUENTE_EMOJI = "Segoe UI Emoji"

SALAS = {   # nombre: (símbolo, color, descripción)
    "Fiesta": ("🎉" if EMOJIS else "✦", "#ff5c93", "Celebra, ríe y comparte el buen ambiente"),
    "Juegos": ("🎮" if EMOJIS else "◆", "#38e0a0", "Retos, partidas y mucha competencia"),
    "Musica": ("🎵" if EMOJIS else "♪", "#9a8cff", "Música sonando mientras conversas"),
}

# Categorías del selector de emojis (botón 😀 junto al campo de texto)
CATEGORIAS_EMOJI = {
    "Caras": "😀 😁 😂 🤣 😊 😍 😘 😎 🤩 🥳 😜 🤔 😅 😭 😡 😴 😇 🙄 😱 🤗 😋 😉 🙂 😢",
    "Gestos": "👍 👎 👏 🙌 🙏 💪 👋 🤞 🤝 👀 💯 🔥 ✨ 💖 💔 😈 🎯 ⭐ 💥 🙈 🙉 🙊 👌 🤘",
    "Fiesta": "🎉 🎊 🎈 🎂 🍰 🍕 🍔 🍟 🍻 🥂 🍾 🎁 💃 🕺 🎤 🍿 🍩 🍫 🍦 🍭 🍹 🎆 🎇 🥳",
    "Juegos": "🎮 ⚽ 🏀 🏆 🥇 🎯 🎲 🧩 👾 🚀 🎳 🏓 🏈 🎰 🃏 🏹 🥊 🏎 🚗 🛡 💣 👑 🎱 🏅",
    "Música": "🎵 🎶 🎧 🎸 🎹 🥁 🎷 🎺 🎻 🎤 📻 🔊 🎼 💿 📀 🎬 🎙 🔔 🎪 🎭 📣 🪘 🪗 💫",
}
CATEGORIA_SALA = {"Fiesta": "Fiesta", "Juegos": "Juegos", "Musica": "Música"}

# Atajos que se convierten en emoji al enviar el mensaje
_ATAJOS = [(":)", "🙂"), (":-)", "🙂"), (":(", "🙁"), (":-(", "🙁"), (";)", "😉"), ("<3", "💖"),
           (":D", "😄"), (":P", "😛"), (":fiesta:", "🎉"), (":pelota:", "⚽"), (":gol:", "⚽"),
           (":musica:", "🎵"), (":fuego:", "🔥"), (":risa:", "😂"), (":corazon:", "💖"),
           (":ok:", "👍"), (":aplauso:", "👏"), (":cohete:", "🚀"), (":trofeo:", "🏆")]
EMOTICONOS = [(re.compile(("(?<![A-Za-z0-9])" if t[-1].isalpha() and not t.endswith(":") else "")
                          + re.escape(t)
                          + ("(?![A-Za-z])" if t[-1].isalpha() and not t.endswith(":") else "")), e)
              for t, e in _ATAJOS]


def con_emojis(texto):
    """Convierte atajos como :) o :fiesta: en emojis."""
    if EMOJIS:
        for patron, emoji in EMOTICONOS:
            texto = patron.sub(emoji, texto)
    return texto
PATRON = re.compile(r"^\[(\d{2}:\d{2}:\d{2})\] ([^:]+): (.*)$")
COLORES_GLOBOS = ["#ff7eb0", "#ffd166", "#5fe0b0", "#59b8ff", "#b79cff", "#ff9a6c"]


def aclarar(color, f=0.55):
    """Mezcla un color #rrggbb con blanco (para brillos)."""
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % tuple(int(c + (255 - c) * f) for c in (r, g, b))


# ===================================================================== avatares
FONDO_AVATAR = "#2f6f9f"
AVATARES = {}   # caché: guarda las imágenes. Si no se guardan, Tk las borra y no se ven.


def identidad(nombre):
    """(color, patrón) propios de cada usuario, calculados a partir de su nombre.
    Usa md5 (no hash()) para que sea el mismo en todos los equipos."""
    d = hashlib.md5(nombre.lower().encode("utf-8")).digest()
    r, g, b = colorsys.hsv_to_rgb(d[0] / 256, 0.55 + 0.25 * (d[1] % 2), 0.95)
    color = "#%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255))
    bits = ((d[2] << 8) | d[3]) & 0x7FFF
    patron = [[(bits >> (fila * 3 + col)) & 1 for col in range(3)] for fila in range(5)]
    if not any(any(f) for f in patron):
        patron[2][1] = 1
    return color, patron


def color_usuario(nombre):
    """Color del nombre en el chat: más oscuro que el del avatar para que se lea sobre fondo claro."""
    d = hashlib.md5(nombre.lower().encode("utf-8")).digest()
    r, g, b = colorsys.hsv_to_rgb(d[0] / 256, 0.75, 0.62)
    return "#%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255))


def avatar_imagen(nombre, celda=6):
    """Avatar tipo «identicon»: cuadrícula 5x5 simétrica, única para cada nombre."""
    clave = (nombre.lower(), celda)
    img = AVATARES.get(clave)
    if img is None:
        margen = celda // 2
        lado = 5 * celda + 2 * margen
        img = tk.PhotoImage(width=lado, height=lado)
        img.put(FONDO_AVATAR, to=(0, 0, lado, lado))
        if nombre:
            color, patron = identidad(nombre)
        else:
            color, patron = MUTED, [[0, 0, 0]] * 2 + [[0, 0, 1]] + [[0, 0, 0]] * 2
        for f in range(5):
            for c in range(5):
                if patron[f][c if c < 3 else 4 - c]:
                    x, y = margen + c * celda, margen + f * celda
                    img.put(color, to=(x, y, x + celda, y + celda))
        AVATARES[clave] = img
    return img


# ============================================================== pixel-art y píldora
def pixel_img(filas, paleta, escala=3, contorno=None):
    """Convierte un dibujo hecho con texto en un icono de pixel-art.
    Cada letra es un color de la paleta; «.» es transparente; el contorno se agrega solo."""
    celdas = {}
    for y, fila in enumerate(filas):
        for x, ch in enumerate(fila):
            if ch in paleta:
                celdas[(x + 1, y + 1)] = paleta[ch]
    if contorno:
        borde = {}
        for (x, y) in celdas:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                p = (x + dx, y + dy)
                if p not in celdas:
                    borde[p] = contorno
        celdas.update(borde)
    img = tk.PhotoImage(width=(len(filas[0]) + 2) * escala, height=(len(filas) + 2) * escala)
    for (x, y), color in celdas.items():
        img.put(color, to=(x * escala, y * escala, (x + 1) * escala, (y + 1) * escala))
    return img


_ICONO_A = ["...aaa...",
            "..aaaaa..",
            "..aa.aa..",
            ".aaa.aaa.",
            ".aa...aa.",
            ".aaaaaaa.",
            ".aaaaaaa.",
            ".aa...aa.",
            ".aa...aa."]
_ICONO_IMAGEN = ["ffffffffff",
                 "fssssssssf",
                 "fsswwssssf",
                 "fsswwssmsf",
                 "fsssssmmmf",
                 "fsssmmmmmf",
                 "fsmmmmmmmf",
                 "fggggggggf",
                 "ffffffffff"]
_ICONO_CORAZON = [".rrr...rrr.",
                  "rhhrr.rrrrr",
                  "rhrrrrrrrrr",
                  "rrrrrrrrrrr",
                  "rrrrrrrrrrr",
                  ".rrrrrrrrr.",
                  "..rrrrrrr..",
                  "...rrrrr...",
                  "....rrr....",
                  ".....r....."]
_ICONO_ESTRELLA = [".....y.....",
                   ".....y.....",
                   "....yyy....",
                   "yyyyyyyyyyy",
                   ".yyyyyyyyy.",
                   "..yyyyyyy..",
                   "..yyyyyyy..",
                   ".yyyyyyyyy.",
                   ".yyyy.yyyy.",
                   ".yyy...yyy.",
                   ".yy.....yy."]
_ICONO_PLAY = ["t......",
               "tt.....",
               "ttt....",
               "tttt...",
               "ttttt..",
               "tttt...",
               "ttt....",
               "tt.....",
               "t......"]


def crear_iconos():
    """Iconos de la barra de herramientas. Hay que guardarlos (si no, Tk los borra)."""
    return {
        "A": pixel_img(_ICONO_A, {"a": "#5cc0f5"}, 3, BORDE),
        "imagen": pixel_img(_ICONO_IMAGEN, {"f": "#ffffff", "s": "#7fd0ff", "w": "#fff7a8",
                                            "m": "#3fae7a", "g": "#2e8f62"}, 3, BORDE),
        "corazon": pixel_img(_ICONO_CORAZON, {"r": "#ff6fa5", "h": "#ffc2dc"}, 3, BORDE),
        "estrella": pixel_img(_ICONO_ESTRELLA, {"y": "#ffd84d"}, 3, BORDE),
        "play": pixel_img(_ICONO_PLAY, {"t": BORDE}, 3),
    }


class Pildora(tk.Canvas):
    """Campo de texto en forma de píldora con borde grueso (como el recuadro de la fecha)."""

    def __init__(self, padre, fondo, relleno, borde, texto, fuente, alto=50, grosor=3):
        super().__init__(padre, bg=fondo, height=alto, highlightthickness=0)
        self.relleno, self.borde, self.grosor = relleno, borde, grosor
        self.entry = tk.Entry(self, font=fuente, bg=relleno, fg=texto, insertbackground=texto,
                              relief="flat", bd=0, highlightthickness=0)
        self.caja_entry = self.create_window(18, alto // 2, window=self.entry, anchor="w")
        self.bind("<Configure>", self._dibujar)
        self.bind("<Button-1>", lambda e: self.entry.focus_set())

    def _dibujar(self, e):
        w, h, g = e.width, e.height, self.grosor
        x0, y0, x1, y1 = g / 2 + 1, g / 2 + 1, w - g / 2 - 1, h - g / 2 - 1
        r = min(20, (y1 - y0) / 2)
        pts = [x0 + r, y0, x0 + r, y0, x1 - r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y0 + r,
               x1, y1 - r, x1, y1 - r, x1, y1, x1 - r, y1, x1 - r, y1, x0 + r, y1, x0 + r, y1,
               x0, y1, x0, y1 - r, x0, y1 - r, x0, y0 + r, x0, y0 + r, x0, y0]
        self.delete("caja")
        self.create_polygon(pts, smooth=True, fill=self.relleno, outline=self.borde,
                            width=g, tags="caja")
        self.tag_lower("caja")
        self.coords(self.caja_entry, 18, h // 2)
        self.itemconfigure(self.caja_entry, width=max(20, w - 36))


# ====================================================================== música
def generar_melodia(ruta):
    """Crea un WAV con un arpegio tranquilo (Am - F - C - G) que se repite sin cortes."""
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
            w = (math.sin(2 * math.pi * f * t) + 0.35 * math.sin(4 * math.pi * f * t)
                 + 0.15 * math.sin(6 * math.pi * f * t))
            buf[(ini + i) % total] += vol * env * w     # el módulo hace el bucle continuo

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


class Musica:
    """Reproduce una pista en bucle sin bloquear la interfaz."""

    def __init__(self, avisar):
        self.avisar = avisar       # función(texto) para mostrar avisos en el chat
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
            cmd = next((c for c in (["afplay"], ["paplay"], ["aplay", "-q"],
                                    ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"])
                        if shutil.which(c[0])), None)
            if cmd is None:
                self.activa = False
                self.avisar("No encontré un reproductor de audio en este equipo.")
                return
            while not stop.is_set():
                self.proc = subprocess.Popen(cmd + [ruta], stdout=subprocess.DEVNULL,
                                             stderr=subprocess.DEVNULL)
                self.proc.wait()
        except Exception as e:      # el audio nunca debe tumbar el chat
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


# ================================================================ interfaz y red
class ClienteChat:
    def __init__(self):
        self.sock = None
        self.cola = queue.Queue()
        self.nombre = None
        self.sala = None
        self.cerrando = False
        self.musica_on = True
        self.anim_job = None      # animación de fondo en curso (after)
        self.globos = []
        self.pelota = None
        self.musica = Musica(lambda t: self.cola.put(f"[{time.strftime('%H:%M:%S')}] [SISTEMA] {t}"))

        self.ventana = tk.Tk()
        self.ventana.title("Chat de salas")
        self.ventana.geometry("900x700")
        self.ventana.minsize(780, 620)
        self.ventana.configure(bg=FONDO)
        self.iconos = crear_iconos()
        self.ventana.protocol("WM_DELETE_WINDOW", self.cerrar)
        self.pantalla_login()
        self.ventana.mainloop()

    # ---------------------------------------------------------- piezas reutilizables
    def crear_tarjeta(self, padre, sala, al_click, activa=True):
        simbolo, color, desc = SALAS[sala]
        f = tk.Frame(padre, bg=PANEL, highlightthickness=3, highlightbackground=BORDE,
                     padx=14, pady=14, cursor="hand2" if activa else "arrow")
        l1 = tk.Label(f, text=simbolo, bg=PANEL, fg=color, font=(FUENTE, 28, "bold"))
        l2 = tk.Label(f, text=sala, bg=PANEL, fg=TEXTO, font=(FUENTE, 13, "bold"))
        l3 = tk.Label(f, text=desc if activa else "Estás aquí", bg=PANEL, fg=MUTED,
                      font=(FUENTE, 9), wraplength=130, justify="center")
        for w in (l1, l2, l3):
            w.pack()
        if activa:
            for w in (f, l1, l2, l3):
                w.bind("<Button-1>", lambda e, s=sala: al_click(s))
        return f

    def boton_plano(self, padre, comando, bg, hover=HOVER, **kw):
        """Etiqueta que se comporta como botón (se ilumina al pasar el mouse)."""
        b = tk.Label(padre, bg=bg, cursor="hand2", **kw)
        b.bind("<Button-1>", lambda e: comando())
        b.bind("<Enter>", lambda e: b.config(bg=hover))
        b.bind("<Leave>", lambda e: b.config(bg=bg))
        return b

    def panel_barra(self, padre):
        """Franja con borde grueso (barra de menú y barra de herramientas)."""
        return tk.Frame(padre, bg=BARRA, highlightthickness=3, highlightbackground=BORDE)

    def marco_ventana(self, padre):
        """Ventana retro: borde grueso y barra de título con los botones «_» y «×»."""
        win = tk.Frame(padre, bg=BG, highlightthickness=4, highlightbackground=BORDE)
        titulo = tk.Frame(win, bg=TITULO, padx=10, pady=8)
        titulo.pack(fill="x")
        estilo = dict(font=(FUENTE, 12, "bold"), fg=BORDE, width=2, highlightthickness=3,
                      highlightbackground=BORDE)
        self.boton_plano(titulo, self.cerrar, BARRA, "#ffffff", text="×", **estilo).pack(side="right")
        self.boton_plano(titulo, self.ventana.iconify, BARRA, "#ffffff", text="_",
                         **estilo).pack(side="right", padx=(0, 6))
        return win, titulo

    # ---------------------------------------------------------- pantalla de entrada
    def pantalla_login(self):
        self.login = tk.Frame(self.ventana, bg=FONDO)
        self.login.pack(fill="both", expand=True)
        win, titulo = self.marco_ventana(self.login)
        win.place(relx=0.5, rely=0.5, anchor="center")
        tk.Label(titulo, image=self.iconos["estrella"], bg=TITULO).pack(side="left", padx=(0, 10))
        tk.Label(titulo, text="Chat de salas", bg=TITULO, fg="white",
                 font=(FUENTE, 14, "bold")).pack(side="left")
        centro = tk.Frame(win, bg=BG, padx=32, pady=14)
        centro.pack()

        tk.Label(centro, text="🎉  🎮  🎵" if EMOJIS else "✦  ◆  ♪", bg=BG, fg=MUTED,
                 font=(FUENTE, 18)).pack()
        tk.Label(centro, text="CHAT DE SALAS", bg=BG, fg=ACENTO, font=(FUENTE, 28, "bold")).pack()
        tk.Label(centro, text="Conversa en tiempo real con quienes estén en tu sala",
                 bg=BG, fg=MUTED, font=(FUENTE, 11)).pack(pady=(0, 18))

        # Vista previa de tu avatar: cambia mientras escribes el nombre
        self.av_login = tk.Label(centro, bg=BG, image=avatar_imagen("", 12))
        self.av_login.pack(pady=(0, 10))
        tk.Label(centro, text="¿Cómo te llamas?", bg=BG, fg=TEXTO, font=(FUENTE, 11, "bold")).pack(anchor="w")
        self.var_nombre = tk.StringVar()
        self.var_nombre.trace_add("write", lambda *a: self.av_login.config(
            image=avatar_imagen(self.var_nombre.get().strip(), 12)))
        self.entry_nombre = tk.Entry(centro, textvariable=self.var_nombre, width=30, font=(FUENTE, 14),
                                     bg=PANEL, fg=TEXTO, insertbackground=TEXTO, relief="flat",
                                     highlightthickness=3, highlightbackground=BORDE, highlightcolor=ACENTO)
        self.entry_nombre.pack(fill="x", pady=(4, 14), ipady=6)
        self.entry_nombre.bind("<Return>", lambda e: self.conectar())
        self.entry_nombre.focus_set()

        tk.Label(centro, text="¿A qué sala quieres entrar?", bg=BG, fg=TEXTO,
                 font=(FUENTE, 11, "bold")).pack(anchor="w")
        fila = tk.Frame(centro, bg=BG)
        fila.pack(pady=(6, 18))
        self.tarjetas = {}
        for i, sala in enumerate(SALAS):
            t = self.crear_tarjeta(fila, sala, self.elegir_sala_login)
            t.grid(row=0, column=i, padx=6)
            self.tarjetas[sala] = t

        self.btn_entrar = tk.Button(centro, text="Entrar a la sala  →", font=(FUENTE, 13, "bold"),
                                    fg=OSCURO, relief="flat", cursor="hand2", pady=8, command=self.conectar,
                                    bd=0, highlightthickness=3, highlightbackground=BORDE)
        self.btn_entrar.pack(fill="x")
        self.elegir_sala_login("Fiesta")

        srv = tk.Frame(centro, bg=BG)
        srv.pack(pady=(14, 0))
        tk.Label(srv, text="Servidor", bg=BG, fg=MUTED, font=(FUENTE, 9)).pack(side="left")
        self.var_host = tk.StringVar(value=HOST)
        self.var_puerto = tk.StringVar(value=str(PORT))
        for var, ancho in ((self.var_host, 16), (self.var_puerto, 6)):
            e = tk.Entry(srv, textvariable=var, width=ancho, bg=PANEL, fg=MUTED, relief="flat",
                         insertbackground=TEXTO, justify="center", highlightthickness=2,
                         highlightbackground=BORDE, highlightcolor=ACENTO)
            e.pack(side="left", padx=4)
            e.bind("<Return>", lambda ev: self.conectar())

    def elegir_sala_login(self, sala):
        self.sala_elegida = sala
        for s, f in self.tarjetas.items():
            f.config(highlightbackground=SALAS[s][1] if s == sala else BORDE)
        self.btn_entrar.config(bg=SALAS[sala][1], activebackground=SALAS[sala][1])

    def conectar(self):
        host = self.var_host.get().strip()
        nombre = self.var_nombre.get().strip()
        sala = self.sala_elegida
        try:
            puerto = int(self.var_puerto.get())
        except ValueError:
            messagebox.showerror("Error", "El puerto debe ser un número")
            return
        if not nombre or len(nombre) > 20 or ":" in nombre or "|" in nombre:
            messagebox.showerror("Nombre inválido",
                                 "Escribe un nombre de hasta 20 caracteres, sin «:» ni «|».")
            self.entry_nombre.focus_set()
            return

        sock = None
        try:
            sock = socket.create_connection((host, puerto), timeout=5)
            # nombre y sala en UN solo mensaje
            sock.sendall(f"{nombre}|{sala}\n".encode("utf-8"))
            archivo = sock.makefile("r", encoding="utf-8", newline="\n")
            respuesta = archivo.readline().strip()
        except OSError as e:
            if sock:
                sock.close()
            messagebox.showerror(
                "Error de conexión",
                f"No se pudo conectar a {host}:{puerto}\n{e}\n\n"
                "Revisa que el servidor esté corriendo y que la IP y el puerto sean correctos.")
            return

        if not respuesta.startswith("OK|"):
            sock.close()
            motivo = respuesta.split("|", 1)[1] if respuesta.startswith("ERROR|") else (
                "Respuesta inesperada. Usa el servidor.py y el cliente.py de esta versión.")
            messagebox.showerror("No se pudo entrar", motivo)
            return

        sock.settimeout(None)
        self.sock = sock
        self.nombre = nombre
        self.sala = sala
        threading.Thread(target=self.recibir, args=(archivo,), daemon=True).start()
        self.login.destroy()
        self.pantalla_chat()
        self.ventana.after(100, self.procesar_cola)

    # ---------------------------------------------------------- pantalla de la sala
    def pantalla_chat(self):
        self.ventana.geometry("920x660")
        self.marco = tk.Frame(self.ventana, bg=FONDO, padx=12, pady=12)
        self.marco.pack(fill="both", expand=True)
        self.win, self.cabecera = self.marco_ventana(self.marco)
        self.win.pack(fill="both", expand=True)

        # --- barra de título: icono de la sala + nombre + descripción
        self.lbl_icono = tk.Label(self.cabecera, font=(FUENTE_EMOJI if EMOJIS else FUENTE, 16), width=2,
                                  highlightthickness=3, highlightbackground=BORDE)
        self.lbl_icono.pack(side="left", padx=(0, 10))
        textos = tk.Frame(self.cabecera, bg=TITULO)
        textos.pack(side="left")
        self.lbl_sala = tk.Label(textos, bg=TITULO, fg="white", font=(FUENTE, 16, "bold"))
        self.lbl_sala.pack(anchor="w")
        self.lbl_desc = tk.Label(textos, bg=TITULO, fg="#e6f6ff", font=(FUENTE, 9))
        self.lbl_desc.pack(anchor="w")

        # --- barra de menú
        menu = self.panel_barra(self.win)
        menu.pack(fill="x", padx=10, pady=(10, 6))
        opciones = [("⇄ Salas", self.dialogo_cambiar)]
        if EMOJIS:
            opciones.append(("Emojis", self.abrir_emojis))
        opciones.append(("Ayuda", self.mostrar_ayuda))
        for texto, comando in opciones:
            self.boton_plano(menu, comando, BARRA, text=texto, font=(FUENTE, 12, "bold"),
                             fg=TEXTO, padx=12, pady=6).pack(side="left")
        self.btn_musica = self.boton_plano(menu, self.alternar_musica, BARRA, font=(FUENTE, 11, "bold"),
                                           fg=TEXTO, padx=12, pady=6)

        # --- barra inferior (se empaqueta ANTES que el chat para que siempre tenga su espacio)
        abajo = tk.Frame(self.win, bg=BG)
        abajo.pack(side="bottom", fill="x", padx=10, pady=(0, 10))
        self.av_yo = tk.Label(abajo, image=avatar_imagen(self.nombre, 7), bd=0,
                              highlightthickness=3, highlightbackground=BORDE)
        self.av_yo.pack(side="left")
        self.boton_plano(abajo, self.enviar, BG, "#ffffff", image=self.iconos["play"],
                         padx=10).pack(side="left")
        self.pildora = Pildora(abajo, BG, PANEL, BORDE, TEXTO, (FUENTE, 13))
        self.pildora.pack(side="left", fill="x", expand=True)
        self.entrada = self.pildora.entry
        self.entrada.bind("<Return>", lambda e: self.enviar())

        # --- barra de herramientas: A (ayuda), imagen (emojis), corazón, estrella
        herr = self.panel_barra(self.win)
        herr.pack(side="bottom", fill="x", padx=10, pady=(0, 6))

        def icono(clave, comando):
            b = self.boton_plano(herr, comando, BARRA, image=self.iconos[clave], padx=8, pady=5)
            b.pack(side="left")
            return b

        icono("A", self.mostrar_ayuda)
        if EMOJIS:
            self.btn_emoji = icono("imagen", self.abrir_emojis)
        icono("corazon", lambda: self.insertar_emoji("💖" if EMOJIS else "<3"))
        icono("estrella", lambda: self.insertar_emoji("⭐" if EMOJIS else "*"))
        self.lbl_usuario = tk.Label(herr, text=f"Conectado como  {self.nombre}", bg=BARRA, fg=MUTED,
                                    font=(FUENTE, 9, "bold"))
        self.lbl_usuario.pack(side="right", padx=12)

        # --- conversación: una tarjeta sobre un fondo animado (globos en Fiesta, pelota en Juegos)
        cont = tk.Frame(self.win, bg=LIENZO, highlightthickness=3, highlightbackground=BORDE)
        cont.pack(fill="both", expand=True, padx=10, pady=(0, 6))
        self.fondo = tk.Canvas(cont, bg=LIENZO, highlightthickness=0)
        self.fondo.pack(fill="both", expand=True)
        centro = tk.Frame(cont, bg=PANEL, highlightthickness=3, highlightbackground=BORDE)
        centro.place(in_=self.fondo, relx=0.5, rely=0.5, relwidth=0.62, relheight=0.96, anchor="center")
        self.centro = centro
        self.chat = tk.Text(centro, bg=PANEL, fg=TEXTO, font=(FUENTE, 11), wrap="word", state="disabled",
                            relief="flat", borderwidth=0, highlightthickness=0, padx=14, pady=10,
                            spacing1=3, spacing3=3, cursor="arrow", width=10, height=1)
        barra = tk.Scrollbar(centro, command=self.chat.yview, bg=BARRA, troughcolor=PANEL,
                             activebackground=TITULO, relief="flat", bd=0)
        self.chat.config(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self.chat.pack(side="left", fill="both", expand=True)
        self.chat.tag_config("hora", foreground=MUTED, font=(FUENTE, 9))
        self.chat.tag_config("sistema", foreground=MUTED, font=(FUENTE, 9, "italic"), justify="center")
        self.chat.tag_config("texto", foreground=TEXTO)
        self.chat.tag_config("cuerpo", foreground=TEXTO, lmargin1=48, lmargin2=48, spacing3=10)
        self.tags_nombre = set()

        self.aplicar_tema()
        self.entrada.focus_set()

    def aplicar_tema(self):
        """Icono, títulos, tamaño de la tarjeta y música según la sala actual."""
        simbolo, color, desc = SALAS[self.sala]
        self.lbl_icono.config(text=simbolo, bg=color, fg=OSCURO)
        self.lbl_sala.config(text=self.sala)
        self.lbl_desc.config(text=desc)
        completo = self.sala == "Musica"      # en Musica no hay animación: el chat ocupa todo
        self.centro.place_configure(relwidth=1.0 if completo else 0.62,
                                    relheight=1.0 if completo else 0.96)
        self.ventana.title(f"{self.nombre} — {self.sala}")
        if self.sala == "Musica":
            self.btn_musica.pack(side="right", padx=(0, 4))
            self.actualizar_boton_musica()
        else:
            self.btn_musica.pack_forget()
        self.actualizar_musica()
        self.iniciar_animacion()

    def mostrar_ayuda(self):
        texto = "Escribe tu mensaje y pulsa Enter (o el triángulo ▶).\n\n"
        if EMOJIS:
            texto += ("Atajos que se convierten en emoji al enviar:\n"
                      "   :)   ;)   <3   :D   :P\n"
                      "   :fiesta:  :musica:  :fuego:  :risa:\n"
                      "   :ok:  :aplauso:  :trofeo:  :cohete:\n\n"
                      "El icono del paisaje abre el selector de emojis;\n"
                      "el corazón y la estrella agregan ese emoji al mensaje.\n\n")
        texto += "En «⇄ Salas» puedes cambiar de sala."
        messagebox.showinfo("Ayuda", texto)

    # ---------------------------------------------------------- fondo animado
    def medidas(self):
        w, h = self.fondo.winfo_width(), self.fondo.winfo_height()
        return (w if w > 50 else 860), (h if h > 50 else 440)

    def iniciar_animacion(self):
        self.detener_animacion()
        self.fondo.delete("all")
        self.globos, self.pelota = [], None
        if self.sala == "Fiesta":
            self.crear_globos()
        elif self.sala == "Juegos":
            self.crear_pelota()
        else:
            return
        self.animar()

    def detener_animacion(self):
        if self.anim_job is not None:
            try:
                self.ventana.after_cancel(self.anim_job)
            except tk.TclError:
                pass
            self.anim_job = None

    def animar(self):
        """Un cuadro de la animación; se repite cada 33 ms (unos 30 cuadros por segundo)."""
        if self.cerrando:
            return
        try:
            w, h = self.medidas()
            if self.sala == "Fiesta":
                self.mover_globos(w, h)
            elif self.sala == "Juegos":
                self.mover_pelota(w, h)
        except tk.TclError:
            return      # la ventana se está cerrando
        self.anim_job = self.ventana.after(33, self.animar)

    # --- globos (sala Fiesta)
    def crear_globos(self):
        w, h = self.medidas()
        c = self.fondo
        for _ in range(14):
            color = random.choice(COLORES_GLOBOS)
            g = {"x": random.uniform(30, max(31, w - 30)), "y": random.uniform(0, h + 60),
                 "r": random.randint(20, 34), "vy": random.uniform(0.7, 1.7),
                 "fase": random.uniform(0, 6.28), "vaiven": random.uniform(8, 18)}
            g["hilo"] = c.create_line(0, 0, 0, 0, 0, 0, 0, 0, fill="#7f9db5", smooth=True)
            g["nudo"] = c.create_polygon(0, 0, 0, 0, 0, 0, fill=color, outline="")
            g["cuerpo"] = c.create_oval(0, 0, 0, 0, fill=color, outline="")
            g["brillo"] = c.create_oval(0, 0, 0, 0, fill=aclarar(color), outline="")
            self.globos.append(g)
            self.dibujar_globo(g)

    def dibujar_globo(self, g):
        c, r, y = self.fondo, g["r"], g["y"]
        x = g["x"] + math.sin(g["fase"]) * g["vaiven"]          # vaivén mientras sube
        c.coords(g["cuerpo"], x - r * 0.82, y - r, x + r * 0.82, y + r)
        c.coords(g["brillo"], x - r * 0.5, y - r * 0.7, x - r * 0.2, y - r * 0.3)
        c.coords(g["nudo"], x, y + r, x - 5, y + r + 8, x + 5, y + r + 8)
        c.coords(g["hilo"], x, y + r + 8, x + 7, y + r + 26, x - 7, y + r + 44, x, y + r + 62)

    def mover_globos(self, w, h):
        for g in self.globos:
            g["y"] -= g["vy"]
            g["fase"] += 0.04
            if g["y"] + g["r"] + 62 < 0:        # salió por arriba: vuelve a subir desde abajo
                g["y"] = h + g["r"] + 10
                g["x"] = random.uniform(30, max(31, w - 30))
            self.dibujar_globo(g)

    # --- pelota (sala Juegos)
    def crear_pelota(self):
        w, h = self.medidas()
        color = SALAS["Juegos"][1]
        c = self.fondo
        p = {"x": random.uniform(60, max(61, w - 60)), "y": h * 0.3, "r": 22, "ang": 0.0, "vy": 0.0,
             "vx": random.choice((-1, 1)) * random.uniform(3.0, 4.5)}
        p["sombra"] = c.create_oval(0, 0, 0, 0, fill="#b9d8ea", outline="")
        p["cuerpo"] = c.create_oval(0, 0, 0, 0, fill=color, outline="")
        p["franja"] = c.create_arc(0, 0, 0, 0, start=0, extent=110, style="arc", outline="white", width=3)
        p["brillo"] = c.create_oval(0, 0, 0, 0, fill=aclarar(color, 0.7), outline="")
        self.pelota = p
        self.dibujar_pelota(h)

    def dibujar_pelota(self, h):
        p, c = self.pelota, self.fondo
        x, y, r = p["x"], p["y"], p["r"]
        c.coords(p["cuerpo"], x - r, y - r, x + r, y + r)
        c.coords(p["franja"], x - r * 0.8, y - r * 0.8, x + r * 0.8, y + r * 0.8)
        c.itemconfigure(p["franja"], start=p["ang"])             # la franja gira: parece que rueda
        c.coords(p["brillo"], x - r * 0.55, y - r * 0.6, x - r * 0.15, y - r * 0.25)
        suelo = h - 8
        escala = max(0.3, 1 - (suelo - y) / h)                   # la sombra se achica al subir
        c.coords(p["sombra"], x - r * escala * 1.2, suelo - 4, x + r * escala * 1.2, suelo + 4)

    def mover_pelota(self, w, h):
        p, r = self.pelota, self.pelota["r"]
        p["vy"] += 0.45                                          # gravedad
        p["x"] += p["vx"]
        p["y"] += p["vy"]
        suelo = h - 8 - r
        if p["y"] >= suelo:                                      # rebota en el suelo, siempre alto
            p["y"] = suelo
            altura = random.uniform(0.55, 0.85) * max(60, h - 2 * r)
            p["vy"] = -math.sqrt(2 * 0.45 * altura)
        elif p["y"] < r:
            p["y"], p["vy"] = r, abs(p["vy"]) * 0.5
        if p["x"] <= r:                                          # rebota en las paredes
            p["x"], p["vx"] = r, abs(p["vx"])
        elif p["x"] >= w - r:
            p["x"], p["vx"] = w - r, -abs(p["vx"])
        p["ang"] = (p["ang"] + p["vx"] * 3) % 360
        self.dibujar_pelota(h)

    # ---------------------------------------------------------- música
    def actualizar_musica(self):
        if self.sala == "Musica" and self.musica_on:
            self.musica.iniciar()
        else:
            self.musica.detener()

    def actualizar_boton_musica(self):
        if EMOJIS:
            texto = "🎵  Música: ON" if self.musica_on else "🔇  Música: OFF"
        else:
            texto = "♪  Música: ON" if self.musica_on else "♪  Música: OFF"
        self.btn_musica.config(text=texto)

    def alternar_musica(self):
        self.musica_on = not self.musica_on
        self.actualizar_boton_musica()
        self.actualizar_musica()

    # ---------------------------------------------------------- mensajes
    def mostrar(self, linea):
        self.chat.config(state="normal")
        m = PATRON.match(linea)
        if "[SISTEMA]" in linea:
            hora, _, texto = linea.partition(" [SISTEMA] ")
            self.chat.insert(tk.END, f"{hora.strip('[]')}  ·  {texto}\n", "sistema")
        elif m:
            hora, autor, texto = m.groups()
            color = color_usuario(autor)
            tag = "n" + color[1:]
            if tag not in self.tags_nombre:
                self.chat.tag_config(tag, foreground=color, font=(FUENTE, 11, "bold"))
                self.tags_nombre.add(tag)
            # línea 1: avatar + nombre + hora   |   línea 2: el mensaje, alineado bajo el nombre
            try:
                self.chat.image_create(tk.END, image=avatar_imagen(autor, 6), padx=4, align="center")
            except tk.TclError:
                pass    # si falla el avatar, el mensaje se muestra igual
            self.chat.insert(tk.END, "  " + autor, tag)
            if autor == self.nombre:
                self.chat.insert(tk.END, " (tú)", "hora")
            self.chat.insert(tk.END, "   " + hora + "\n", "hora")
            self.chat.insert(tk.END, texto + "\n", "cuerpo")
        else:
            self.chat.insert(tk.END, linea + "\n", "texto")
        self.chat.see(tk.END)
        self.chat.config(state="disabled")

    def enviar(self):
        mensaje = con_emojis(self.entrada.get().strip())
        if mensaje:
            self.enviar_linea(mensaje)
            self.entrada.delete(0, tk.END)

    def abrir_emojis(self):
        """Ventanita con emojis por categorías; al pulsar uno se agrega al mensaje."""
        win = getattr(self, "ventana_emojis", None)
        try:
            if win is not None and win.winfo_exists():
                win.destroy()                       # el mismo botón la abre y la cierra
                self.ventana_emojis = None
                return
        except tk.TclError:
            pass
        color = SALAS[self.sala][1]
        win = tk.Toplevel(self.ventana)
        self.ventana_emojis = win
        win.title("Emojis")
        win.configure(bg=BG)
        win.transient(self.ventana)
        win.resizable(False, False)
        win.bind("<Escape>", lambda e: win.destroy())
        barra = tk.Frame(win, bg=BG)
        barra.pack(fill="x", padx=8, pady=(8, 4))
        cuadro = tk.Frame(win, bg=PANEL)
        cuadro.pack(padx=8, pady=(0, 8))
        pestanas = {}

        def mostrar_categoria(nombre):
            for w in cuadro.winfo_children():
                w.destroy()
            for i, emoji in enumerate(CATEGORIAS_EMOJI[nombre].split()):
                tk.Button(cuadro, text=emoji, font=(FUENTE_EMOJI, 16), width=2, bg=PANEL, fg=TEXTO,
                          activebackground=BARRA, relief="flat", cursor="hand2",
                          command=lambda e=emoji: self.insertar_emoji(e)).grid(
                              row=i // 8, column=i % 8, padx=1, pady=1)
            for n, b in pestanas.items():
                b.config(bg=color if n == nombre else BARRA, fg=OSCURO if n == nombre else TEXTO)

        for nombre in CATEGORIAS_EMOJI:
            b = tk.Button(barra, text=nombre, font=(FUENTE, 9, "bold"), relief="flat", cursor="hand2",
                          padx=8, highlightthickness=2, highlightbackground=BORDE,
                          command=lambda n=nombre: mostrar_categoria(n))
            b.pack(side="left", padx=2)
            pestanas[nombre] = b
        mostrar_categoria(CATEGORIA_SALA[self.sala])      # empieza en la categoría de tu sala

        win.update_idletasks()                            # se abre justo encima del botón
        x = self.btn_emoji.winfo_rootx()
        y = max(0, self.btn_emoji.winfo_rooty() - win.winfo_reqheight() - 8)
        win.geometry(f"+{x}+{y}")

    def insertar_emoji(self, emoji):
        self.entrada.insert(tk.INSERT, emoji)
        self.entrada.focus_set()

    def dialogo_cambiar(self):
        dlg = tk.Toplevel(self.ventana)
        dlg.title("Cambiar de sala")
        dlg.configure(bg=BG)
        dlg.transient(self.ventana)
        dlg.resizable(False, False)
        tk.Label(dlg, text="¿A qué sala quieres ir?", bg=BG, fg=TEXTO,
                 font=(FUENTE, 13, "bold")).pack(padx=24, pady=(18, 8))
        fila = tk.Frame(dlg, bg=BG)
        fila.pack(padx=20, pady=(0, 20))

        def elegir(sala):
            dlg.destroy()
            self.enviar_linea(f"/cambiar:{sala}")   # la pantalla cambia cuando el servidor confirma

        for i, sala in enumerate(SALAS):
            t = self.crear_tarjeta(fila, sala, elegir, activa=(sala != self.sala))
            if sala == self.sala:
                t.config(highlightbackground=SALAS[sala][1])
            t.grid(row=0, column=i, padx=6)
        try:
            dlg.grab_set()
        except tk.TclError:
            pass

    # ---------------------------------------------------------- red
    def enviar_linea(self, texto):
        try:
            self.sock.sendall((texto + "\n").encode("utf-8"))
        except OSError:
            self.conexion_perdida()

    def recibir(self, archivo):
        """Hilo de lectura: solo mete líneas en la cola."""
        try:
            for linea in archivo:
                self.cola.put(linea.rstrip("\n"))
        except (OSError, ValueError):
            pass
        finally:
            self.cola.put(None)

    def procesar_cola(self):
        """Corre en el hilo de Tkinter: vacía la cola y actualiza la interfaz."""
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
                    self.chat.config(state="normal")
                    self.chat.delete("1.0", tk.END)     # cada sala tiene su propio chat
                    self.chat.config(state="disabled")
                    self.aplicar_tema()
                else:
                    try:
                        self.mostrar(linea)
                    except Exception:
                        traceback.print_exc()   # se ve en la consola; el chat sigue funcionando
                        self.chat.config(state="normal")
                        self.chat.insert(tk.END, linea + "\n", "texto")
                        self.chat.config(state="disabled")
        except queue.Empty:
            pass
        self.ventana.after(100, self.procesar_cola)

    def conexion_perdida(self):
        if self.cerrando:
            return
        self.cerrando = True
        self.detener_animacion()
        self.musica.detener()
        messagebox.showwarning("Desconectado", "Se perdió la conexión con el servidor.")
        self.ventana.destroy()

    def cerrar(self):
        self.cerrando = True
        self.detener_animacion()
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
