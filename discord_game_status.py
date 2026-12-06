"""
Discord Game Status - Rich Presence personalizado
-------------------------------------------------
Instalar dependencias:
    pip install customtkinter pypresence requests

Requisitos:
    - Discord de ESCRITORIO abierto en el mismo PC.
    - Un Client ID y un Bot Token de TU aplicación (ver instrucciones al final del chat).
"""

import json
import os
import queue
import threading
import time
from pathlib import Path

import customtkinter as ctk
import requests
from pypresence import Presence

try:
    from pypresence.exceptions import DiscordNotFound
except Exception:  # pragma: no cover
    class DiscordNotFound(Exception):
        pass

# ----------------------------------------------------------------------------
# Configuración general
# ----------------------------------------------------------------------------
BASE_DIR = Path(r"C:\Users\joses\Downloads\discord preciensia")
try:
    BASE_DIR.mkdir(parents=True, exist_ok=True)
    os.chdir(BASE_DIR)  # el proyecto trabaja siempre dentro de esta carpeta
except Exception as _e:  # pragma: no cover
    print(f"Aviso: no se pudo preparar la carpeta {BASE_DIR}: {_e}")
CONFIG_PATH = BASE_DIR / "config.json"
API_URL = "https://discord.com/api/v10/applications/@me"

GAMES = [
    "Minecraft",
    "Grand Theft Auto V",
    "League of Legends",
    "Valorant",
    "Fortnite",
    "Counter-Strike 2",
    "Roblox",
    "Elden Ring",
    "Red Dead Redemption 2",
    "Cyberpunk 2077",
    "The Witcher 3: Wild Hunt",
    "Dota 2",
    "Apex Legends",
    "Overwatch 2",
    "Call of Duty: Warzone",
    "Call of Duty: Black Ops 6",
    "Rocket League",
    "Among Us",
    "Terraria",
    "Stardew Valley",
    "The Sims 4",
    "EA Sports FC 25",
    "Rainbow Six Siege",
    "PUBG: Battlegrounds",
    "Genshin Impact",
    "Baldur's Gate 3",
    "Hogwarts Legacy",
    "God of War",
    "God of War Ragnarök",
    "The Last of Us Part I",
    "Marvel's Spider-Man 2",
    "Horizon Zero Dawn",
    "Ghost of Tsushima",
    "Hades",
    "Hollow Knight",
    "Celeste",
    "Dark Souls III",
    "Sekiro: Shadows Die Twice",
    "Bloodborne",
    "Zelda: Breath of the Wild",
    "Zelda: Tears of the Kingdom",
    "Super Mario Odyssey",
    "Mario Kart 8 Deluxe",
    "Super Smash Bros. Ultimate",
    "Animal Crossing: New Horizons",
    "Pokémon Scarlet & Violet",
    "Splatoon 3",
    "Fall Guys",
    "Rust",
    "ARK: Survival Evolved",
    "Valheim",
    "Palworld",
    "Lethal Company",
    "Phasmophobia",
    "Dead by Daylight",
    "Left 4 Dead 2",
    "Half-Life: Alyx",
    "Portal 2",
    "Team Fortress 2",
    "CS:GO",
    "Garry's Mod",
    "World of Warcraft",
    "Diablo IV",
    "Path of Exile",
    "Lost Ark",
    "Final Fantasy XIV",
    "Final Fantasy VII Remake",
    "Black Desert Online",
    "Destiny 2",
    "Halo Infinite",
    "Gears 5",
    "Forza Horizon 5",
    "Need for Speed Unbound",
    "Gran Turismo 7",
    "Assassin's Creed Valhalla",
    "Assassin's Creed Odyssey",
    "Far Cry 5",
    "Watch Dogs 2",
    "Battlefield 2042",
    "Battlefield 1",
    "Resident Evil 4",
    "Resident Evil Village",
    "Silent Hill 2",
    "Monster Hunter: World",
    "Monster Hunter Rise",
    "Street Fighter 6",
    "Tekken 8",
    "Mortal Kombat 1",
    "Hearthstone",
    "Teamfight Tactics",
    "Brawl Stars",
    "Clash Royale",
    "Clash of Clans",
    "Candy Crush Saga",
    "Free Fire",
    "Mobile Legends: Bang Bang",
    "Honkai: Star Rail",
    "Subnautica",
    "No Man's Sky",
    "Cities: Skylines",
]

# Opciones del selector de tiempo -> segundos ya transcurridos
TIME_OPTIONS = {
    "Desde ahora (00:00)": 0,
    "30 min": 30 * 60,
    "1 hora": 60 * 60,
    "2 horas": 2 * 60 * 60,
    "5 horas": 5 * 60 * 60,
}

COLOR_OK = "#3ba55d"
COLOR_ERR = "#ed4245"
COLOR_INFO = "#b9bbbe"
COLOR_SELECTED = ("#c4c9ce", "#3b3f45")


# ----------------------------------------------------------------------------
# Aplicación
# ----------------------------------------------------------------------------
class DiscordStatusApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.title("Discord Game Status")
        self.geometry("1040x740")
        self.minsize(940, 700)

        # Estado interno
        self.rpc = None
        self.rpc_lock = threading.Lock()
        self.msg_queue = queue.Queue()
        self.last_app_name = None
        self.last_client_id = None
        self.selected_button = None
        self.game_buttons = {}  # nombre -> botón

        self._build_ui()
        self._load_config()
        self._populate_games()
        self._filter_games()

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(100, self._poll_queue)

    # ------------------------------------------------------------------
    # Construcción de la interfaz
    # ------------------------------------------------------------------
    def _build_ui(self):
        self.grid_columnconfigure(0, weight=4, uniform="cols")
        self.grid_columnconfigure(1, weight=5, uniform="cols")
        self.grid_rowconfigure(0, weight=1)

        # ---------------- Panel izquierdo ----------------
        left = ctk.CTkFrame(self, corner_radius=12)
        left.grid(row=0, column=0, sticky="nsew", padx=(14, 7), pady=14)
        left.grid_columnconfigure(0, weight=1)
        left.grid_rowconfigure(2, weight=1)

        ctk.CTkLabel(
            left, text="🎮  Top 100 Juegos",
            font=ctk.CTkFont(size=20, weight="bold"),
        ).grid(row=0, column=0, sticky="w", padx=16, pady=(14, 8))

        self.search_var = ctk.StringVar()
        self.search_var.trace_add("write", lambda *_: self._filter_games())
        self.search_entry = ctk.CTkEntry(
            left, textvariable=self.search_var,
            placeholder_text="🔍  Buscar juego...", height=36,
        )
        self.search_entry.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 8))

        self.games_frame = ctk.CTkScrollableFrame(left, corner_radius=8)
        self.games_frame.grid(row=2, column=0, sticky="nsew", padx=10, pady=(0, 6))

        self.count_label = ctk.CTkLabel(left, text="", text_color=COLOR_INFO)
        self.count_label.grid(row=3, column=0, sticky="w", padx=16, pady=(0, 10))

        # ---------------- Panel derecho ----------------
        right = ctk.CTkFrame(self, corner_radius=12)
        right.grid(row=0, column=1, sticky="nsew", padx=(7, 14), pady=14)
        right.grid_columnconfigure(0, weight=1)

        r = 0
        ctk.CTkLabel(
            right, text="⚙️  Control y Estado",
            font=ctk.CTkFont(size=20, weight="bold"),
        ).grid(row=r, column=0, sticky="w", padx=20, pady=(14, 6))

        # --- Credenciales ---
        r += 1
        cred = ctk.CTkFrame(right, fg_color=("gray90", "gray17"), corner_radius=8)
        cred.grid(row=r, column=0, sticky="ew", padx=20, pady=(4, 8))
        cred.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(cred, text="Client ID").grid(
            row=0, column=0, sticky="w", padx=(12, 8), pady=(10, 4))
        self.client_id_entry = ctk.CTkEntry(
            cred, placeholder_text="ID de tu aplicación (solo números)")
        self.client_id_entry.grid(row=0, column=1, sticky="ew", padx=(0, 12), pady=(10, 4))

        ctk.CTkLabel(cred, text="Bot Token").grid(
            row=1, column=0, sticky="w", padx=(12, 8), pady=(4, 10))
        self.token_entry = ctk.CTkEntry(
            cred, placeholder_text="Token del bot de tu aplicación", show="•")
        self.token_entry.grid(row=1, column=1, sticky="ew", padx=(0, 12), pady=(4, 10))

        # --- Juego seleccionado ---
        r += 1
        ctk.CTkLabel(
            right, text="Juego seleccionado",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).grid(row=r, column=0, sticky="w", padx=20, pady=(6, 2))

        r += 1
        self.game_entry = ctk.CTkEntry(
            right, height=38, placeholder_text="Elige un juego de la lista o escribe uno...")
        self.game_entry.grid(row=r, column=0, sticky="ew", padx=20, pady=(0, 6))

        # --- Detalles ---
        r += 1
        ctk.CTkLabel(
            right, text="Línea principal (opcional)",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).grid(row=r, column=0, sticky="w", padx=20, pady=(6, 2))

        r += 1
        self.details_entry = ctk.CTkEntry(
            right, height=36, placeholder_text="Ej: Jugando en Ranked / Modo Historia")
        self.details_entry.grid(row=r, column=0, sticky="ew", padx=20, pady=(0, 6))

        r += 1
        ctk.CTkLabel(
            right, text="Estado secundario (opcional)",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).grid(row=r, column=0, sticky="w", padx=20, pady=(6, 2))

        r += 1
        self.state_entry = ctk.CTkEntry(
            right, height=36, placeholder_text="Ej: En grupo 3/5")
        self.state_entry.grid(row=r, column=0, sticky="ew", padx=20, pady=(0, 6))

        # --- Tiempo ---
        r += 1
        time_frame = ctk.CTkFrame(right, fg_color=("gray90", "gray17"), corner_radius=8)
        time_frame.grid(row=r, column=0, sticky="ew", padx=20, pady=(10, 6))
        time_frame.grid_columnconfigure(1, weight=1)

        self.time_switch = ctk.CTkSwitch(
            time_frame, text="Mostrar tiempo transcurrido",
            command=self._on_switch_toggle,
        )
        self.time_switch.grid(row=0, column=0, columnspan=2, sticky="w", padx=14, pady=(12, 6))
        self.time_switch.select()

        ctk.CTkLabel(time_frame, text="Empezar desde:").grid(
            row=1, column=0, sticky="w", padx=(14, 8), pady=(0, 12))
        self.time_menu = ctk.CTkOptionMenu(
            time_frame, values=list(TIME_OPTIONS.keys()))
        self.time_menu.grid(row=1, column=1, sticky="ew", padx=(0, 14), pady=(0, 12))
        self.time_menu.set("Desde ahora (00:00)")

        # --- Botones ---
        r += 1
        self.apply_btn = ctk.CTkButton(
            right, text="Cambiar Estado en Discord", height=52,
            font=ctk.CTkFont(size=16, weight="bold"),
            fg_color="#5865F2", hover_color="#4752C4",
            command=self._on_apply,
        )
        self.apply_btn.grid(row=r, column=0, sticky="ew", padx=20, pady=(12, 6))

        r += 1
        self.stop_btn = ctk.CTkButton(
            right, text="Detener / Limpiar Estado", height=42,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#ED4245", hover_color="#C03537",
            command=self._on_stop,
        )
        self.stop_btn.grid(row=r, column=0, sticky="ew", padx=20, pady=(0, 6))

        r += 1
        self.status_label = ctk.CTkLabel(
            right, text="Listo.", text_color=COLOR_INFO,
            wraplength=430, justify="left", anchor="w",
        )
        self.status_label.grid(row=r, column=0, sticky="ew", padx=20, pady=(6, 12))

    # ------------------------------------------------------------------
    # Lista de juegos
    # ------------------------------------------------------------------
    def _populate_games(self):
        for name in GAMES:
            btn = ctk.CTkButton(
                self.games_frame, text=name, anchor="w", height=34,
                fg_color="transparent",
                text_color=("gray10", "gray90"),
                hover_color=("gray80", "gray28"),
            )
            btn.configure(command=lambda n=name, b=btn: self._select_game(n, b))
            self.game_buttons[name] = btn

    def _filter_games(self):
        query = self.search_var.get().strip().lower()
        for btn in self.game_buttons.values():
            btn.pack_forget()
        shown = 0
        for name, btn in self.game_buttons.items():
            if query in name.lower():
                btn.pack(fill="x", padx=4, pady=1)
                shown += 1
        self.count_label.configure(text=f"{shown} de {len(GAMES)} juegos")

    def _select_game(self, name, button):
        if self.selected_button is not None:
            try:
                self.selected_button.configure(fg_color="transparent")
            except Exception:
                pass
        self.selected_button = button
        button.configure(fg_color=COLOR_SELECTED)
        self.game_entry.delete(0, "end")
        self.game_entry.insert(0, name)

    def _on_switch_toggle(self):
        state = "normal" if self.time_switch.get() == 1 else "disabled"
        self.time_menu.configure(state=state)

    # ------------------------------------------------------------------
    # Configuración (config.json)
    # ------------------------------------------------------------------
    def _load_config(self):
        try:
            if CONFIG_PATH.exists():
                data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
                self.client_id_entry.insert(0, str(data.get("client_id", "")))
                self.token_entry.insert(0, str(data.get("bot_token", "")))
                self._set_status("Credenciales cargadas desde config.json", COLOR_INFO)
        except Exception as e:
            self._set_status(f"No se pudo leer config.json: {e}", COLOR_ERR)

    def _save_config(self, client_id, token):
        try:
            CONFIG_PATH.write_text(
                json.dumps({"client_id": client_id, "bot_token": token},
                           indent=4, ensure_ascii=False),
                encoding="utf-8",
            )
        except Exception as e:
            self._set_status(f"No se pudo guardar config.json: {e}", COLOR_ERR)

    # ------------------------------------------------------------------
    # Utilidades UI / hilos
    # ------------------------------------------------------------------
    def _set_status(self, text, color=COLOR_INFO):
        self.status_label.configure(text=text, text_color=color)

    def _set_busy(self, busy):
        state = "disabled" if busy else "normal"
        self.apply_btn.configure(state=state)
        self.stop_btn.configure(state=state)

    def _poll_queue(self):
        try:
            while True:
                kind, *payload = self.msg_queue.get_nowait()
                if kind == "status":
                    self._set_status(payload[0], payload[1])
                elif kind == "busy":
                    self._set_busy(payload[0])
        except queue.Empty:
            pass
        self.after(100, self._poll_queue)

    def _post_status(self, text, color=COLOR_INFO):
        self.msg_queue.put(("status", text, color))

    def _post_busy(self, busy):
        self.msg_queue.put(("busy", busy))

    # ------------------------------------------------------------------
    # Acciones
    # ------------------------------------------------------------------
    def _on_apply(self):
        client_id = self.client_id_entry.get().strip()
        token = self.token_entry.get().strip()
        game = self.game_entry.get().strip()
        details = self.details_entry.get().strip() or None
        state = self.state_entry.get().strip() or None

        # Validaciones
        if not client_id.isdigit():
            self._set_status("❌ El Client ID debe contener solo números.", COLOR_ERR)
            return
        if not token:
            self._set_status("❌ Falta el Bot Token.", COLOR_ERR)
            return
        if not (2 <= len(game) <= 32):
            self._set_status(
                "❌ El nombre del juego debe tener entre 2 y 32 caracteres "
                "(límite de Discord para nombres de aplicación).", COLOR_ERR)
            return
        low = game.lower()
        for banned in ("discord", "clyde"):
            if banned in low:
                self._set_status(
                    f"❌ Discord no permite '{banned}' en el nombre de una aplicación.",
                    COLOR_ERR)
                return
        for label, value in (("La línea principal", details), ("El estado secundario", state)):
            if value is not None and not (2 <= len(value) <= 128):
                self._set_status(
                    f"❌ {label} debe tener entre 2 y 128 caracteres.", COLOR_ERR)
                return

        start = None
        if self.time_switch.get() == 1:
            offset = TIME_OPTIONS.get(self.time_menu.get(), 0)
            start = int(time.time()) - offset

        self._save_config(client_id, token)
        self._set_busy(True)
        self._set_status("⏳ Actualizando nombre de la aplicación y conectando...", COLOR_INFO)

        threading.Thread(
            target=self._apply_worker,
            args=(client_id, token, game, details, state, start),
            daemon=True,
        ).start()

    def _on_stop(self):
        self._set_busy(True)
        self._set_status("⏳ Limpiando estado...", COLOR_INFO)
        threading.Thread(target=self._stop_worker, daemon=True).start()

    # ------------------------------------------------------------------
    # Lógica de Discord (se ejecuta en hilos)
    # ------------------------------------------------------------------
    def _close_rpc(self):
        """Cierra la conexión RPC actual (llamar con rpc_lock tomado)."""
        if self.rpc is not None:
            try:
                self.rpc.clear()
            except Exception:
                pass
            try:
                self.rpc.close()
            except Exception:
                pass
            self.rpc = None

    def _patch_app_name(self, token, name):
        """Cambia el nombre de la aplicación vía API de Discord."""
        headers = {
            "Authorization": f"Bot {token}",
            "Content-Type": "application/json",
        }
        try:
            resp = requests.patch(API_URL, headers=headers, json={"name": name}, timeout=15)
        except requests.RequestException as e:
            raise RuntimeError(f"Error de red al contactar con Discord: {e}")

        if resp.status_code == 200:
            return
        if resp.status_code == 401:
            raise RuntimeError("Bot Token inválido (401). Genera uno nuevo con 'Reset Token'.")
        if resp.status_code == 429:
            try:
                retry = resp.json().get("retry_after", "?")
            except Exception:
                retry = "?"
            raise RuntimeError(
                f"Discord limita los cambios de nombre (429). Espera ~{retry} s y reintenta.")
        try:
            detail = resp.json()
        except Exception:
            detail = resp.text[:200]
        raise RuntimeError(f"Discord rechazó el cambio de nombre ({resp.status_code}): {detail}")

    def _apply_worker(self, client_id, token, game, details, state, start):
        try:
            with self.rpc_lock:
                self._close_rpc()

                # 1) Cambiar el nombre de la aplicación (solo si hace falta)
                if game != self.last_app_name or client_id != self.last_client_id:
                    self._patch_app_name(token, game)
                    self.last_app_name = game
                    self.last_client_id = client_id
                    time.sleep(1.5)  # margen para que Discord propague el nombre

                # 2) Conectar Rich Presence y publicar
                rpc = Presence(client_id)
                rpc.connect()
                rpc.update(details=details, state=state, start=start)
                self.rpc = rpc

            self._post_status(f"✅ Estado activo: Jugando a {game}", COLOR_OK)
        except DiscordNotFound:
            self._post_status(
                "❌ No se encontró Discord. Abre la app de ESCRITORIO y reintenta.", COLOR_ERR)
        except Exception as e:
            self._post_status(f"❌ {type(e).__name__}: {e}", COLOR_ERR)
        finally:
            self._post_busy(False)

    def _stop_worker(self):
        try:
            with self.rpc_lock:
                had_rpc = self.rpc is not None
                self._close_rpc()
            if had_rpc:
                self._post_status("🛑 Estado detenido y limpiado.", COLOR_OK)
            else:
                self._post_status("No hay ningún estado activo.", COLOR_INFO)
        except Exception as e:
            self._post_status(f"❌ {type(e).__name__}: {e}", COLOR_ERR)
        finally:
            self._post_busy(False)

    # ------------------------------------------------------------------
    def _on_close(self):
        try:
            with self.rpc_lock:
                self._close_rpc()
        except Exception:
            pass
        self.destroy()


if __name__ == "__main__":
    app = DiscordStatusApp()
    app.mainloop()
