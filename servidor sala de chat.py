"""
Servidor de chat con salas (Fiesta, Juegos, Musica).
Soporta lista de usuarios conectados (USERS|...) y aviso de escritura (/typing -> TYPING|...).
"""
import os
import socket
import sys
import threading
from datetime import datetime

HOST = "192.168.0.111"
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 5000
MAX_MENSAJE = 500

salas = {
    "Fiesta": set(),
    "Juegos": set(),
    "Musica": set(),
}
lock = threading.Lock()       # protege salas y cliente.sala
log_lock = threading.Lock()   # evita que se mezclen líneas en la consola

COLORES = {"Fiesta": "\033[95m", "Juegos": "\033[92m", "Musica": "\033[96m"}
GRIS = "\033[90m"
NEGRITA = "\033[1m"
RESET = "\033[0m"


class Cliente:
    def __init__(self, sock):
        self.sock = sock
        self.nombre = ""
        self.sala = None
        self.lock_envio = threading.Lock()

    def enviar(self, texto):
        try:
            with self.lock_envio:
                self.sock.sendall((texto + "\n").encode("utf-8"))
            return True
        except OSError:
            return False  # el hilo de ese cliente se encarga de limpiar


def hora():
    return datetime.now().strftime("%H:%M:%S")


def log(sala, texto):
    """Línea de consola con la etiqueta de la sala en su color."""
    color = COLORES.get(sala, "")
    with log_lock:
        print(f"{color}{NEGRITA}[{sala:<6}]{RESET} {texto}", flush=True)


def resumen():
    """Cuántos usuarios hay en cada sala."""
    with lock:
        return " | ".join(f"{s}: {len(u)}" for s, u in salas.items())


def enviar_sala(mensaje, sala, excluir=None):
    """Envía a todos los que están en esa sala (opcionalmente excluyendo a un cliente)."""
    with lock:
        destinos = [c for c in salas[sala] if c is not excluir]
    for c in destinos:
        c.enviar(mensaje)


def enviar_usuarios(sala):
    """Envía la lista actualizada de nombres conectados en esa sala."""
    with lock:
        nombres = sorted((c.nombre for c in salas[sala]), key=str.lower)
    enviar_sala(f"USERS|{','.join(nombres)}", sala)


def cambiar_sala(c, nueva):
    with lock:
        if nueva not in salas:
            error = "Esa sala no existe"
        elif nueva == c.sala:
            error = "Ya estás en esa sala"
        else:
            error = None
            anterior = c.sala
            salas[anterior].discard(c)
            salas[nueva].add(c)
            c.sala = nueva
    if error:
        c.enviar(f"[{hora()}] [SISTEMA] {error}")
        return
    enviar_sala(f"[{hora()}] [SISTEMA] {c.nombre} salió de la sala", anterior)
    enviar_usuarios(anterior)
    c.enviar(f"SALA|{nueva}")
    enviar_sala(f"[{hora()}] [SISTEMA] {c.nombre} entró en la sala", nueva)
    enviar_usuarios(nueva)
    log(anterior, f"{GRIS}← {c.nombre} se fue a {nueva}{RESET}")
    log(nueva, f"{GRIS}→ {c.nombre} llegó desde {anterior}   ({resumen()}){RESET}")


def manejar_cliente(sock, direccion):
    c = Cliente(sock)
    registrado = False
    try:
        archivo = sock.makefile("r", encoding="utf-8", newline="\n")

        # --- primera línea: nombre|sala ---
        nombre, _, sala = archivo.readline().strip().partition("|")
        nombre, sala = nombre.strip(), sala.strip()
        if not nombre or len(nombre) > 20 or any(ch in nombre for ch in (":", "|", ",")):
            c.enviar("ERROR|Nombre inválido (de 1 a 20 caracteres, sin «:», «|» ni «,»)")
            return
        if sala not in salas:
            c.enviar("ERROR|Esa sala no existe")
            return
        c.nombre = nombre
        with lock:
            c.sala = sala
            salas[sala].add(c)
            registrado = True
        c.enviar(f"OK|{sala}")
        enviar_sala(f"[{hora()}] [SISTEMA] {nombre} entró en {sala}", sala)
        enviar_usuarios(sala)
        log(sala, f"{GRIS}→ {nombre} entró  {direccion[0]}   ({resumen()}){RESET}")

        # --- mensajes ---
        for linea in archivo:
            mensaje = linea.strip()
            if not mensaje:
                continue
            if mensaje.startswith("/cambiar:"):
                cambiar_sala(c, mensaje.split(":", 1)[1].strip())
                continue
            if mensaje == "/typing":
                with lock:
                    sala_actual = c.sala
                enviar_sala(f"TYPING|{c.nombre}", sala_actual, excluir=c)
                continue
            mensaje = mensaje[:MAX_MENSAJE]
            with lock:
                sala_actual = c.sala
            enviar_sala(f"[{hora()}] {nombre}: {mensaje}", sala_actual)
            log(sala_actual, f"{GRIS}{hora()}{RESET} {NEGRITA}{nombre}{RESET}: {mensaje}")
    except ConnectionError:
        pass  # el cliente cerró de golpe (ventana cerrada, red caída): es normal
    except (OSError, UnicodeDecodeError, ValueError) as e:
        with log_lock:
            print(f"{GRIS}Conexión {direccion[0]} terminó con error: {e}{RESET}", flush=True)
    finally:
        if registrado:
            with lock:
                sala = c.sala
                salas[sala].discard(c)
            enviar_sala(f"[{hora()}] [SISTEMA] {c.nombre} salió del chat", sala)
            enviar_usuarios(sala)
            log(sala, f"{GRIS}← {c.nombre} salió del chat   ({resumen()}){RESET}")
        try:
            sock.close()
        except OSError:
            pass


def main():
    os.system("")  # activa los colores ANSI en la consola de Windows
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # los emojis no deben fallar al imprimir
    except (AttributeError, ValueError):
        pass
    servidor = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    servidor.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    servidor.bind((HOST, PORT))
    servidor.listen()
    print(f"{NEGRITA}=== SERVIDOR DE CHAT INICIADO ==={RESET}")
    print(f"Puerto: {PORT}   (Ctrl+C para detener)")
    print("Salas: " + "  ".join(f"{COLORES[s]}{s}{RESET}" for s in salas))
    print("Aquí verás todo lo que se escribe en cada sala.\n", flush=True)
    try:
        while True:
            sock, direccion = servidor.accept()
            threading.Thread(target=manejar_cliente, args=(sock, direccion), daemon=True).start()
    except KeyboardInterrupt:
        print("\nServidor detenido.")
    finally:
        servidor.close()


if __name__ == "__main__":
    main()
