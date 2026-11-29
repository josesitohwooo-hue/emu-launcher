# -*- coding: utf-8 -*-
"""Emu Launcher: lanzador de emuladores con 5 temas (PS4, PS3, Switch, Vita, Wii).
Dependencia: pygame. tkinter (incluido en Python) se usa solo para los diálogos de archivos."""
import json, os, sys, math, time, random, zlib, subprocess, datetime, ctypes, io, threading
import urllib.request, urllib.parse, re, html as _html
import tkinter as tk
from tkinter import filedialog, simpledialog, messagebox
import pygame

import struct

class DiscordRPC:
    def __init__(self, client_id="1312145678901234567"):
        self.cid = client_id
        self.pipe = None
        self.state = "En el menú"
        self.details = "Emulador Universal"
        self.start_ts = int(time.time())
        threading.Thread(target=self._loop, daemon=True).start()

    def set_activity(self, details, state):
        self.details = details
        self.state = state
        self.start_ts = int(time.time())

    def _send(self, op, payload):
        data = json.dumps(payload).encode("utf-8")
        self.pipe.write(struct.pack("<II", op, len(data)) + data)
        self.pipe.flush()

    def _loop(self):
        while running:
            if self.pipe is None:
                for i in range(10):
                    try:
                        self.pipe = open(r"\\.\pipe\discord-ipc-%d" % i, "r+b", buffering=0)
                        self._send(0, {"v": 1, "client_id": self.cid})
                        self.pipe.read(1024)
                        break
                    except Exception:
                        self.pipe = None
                if self.pipe is None:
                    time.sleep(5)
                    continue
            try:
                self._send(1, {
                    "cmd": "SET_ACTIVITY",
                    "args": {
                        "pid": os.getpid(),
                        "activity": {
                            "details": self.details,
                            "state": self.state,
                            "timestamps": {"start": self.start_ts},
                            "assets": {"large_text": "Emulador Universal"}
                        }
                    },
                    "nonce": str(time.time())
                })
                self.pipe.read(1024)
            except Exception:
                try: self.pipe.close()
                except Exception: pass
                self.pipe = None
            time.sleep(4)

discord_rpc = DiscordRPC()

BASE = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
CFG_PATH = os.path.join(BASE, "config.json")
THEMES = ["PlayStation 4", "PlayStation 3", "Nintendo Switch", "PS Vita", "Nintendo Wii"]
BARS = {2: [("Ajustes", "settings", "gear"), ("Tema", "theme", "theme"), ("Claro/Oscuro", "dark", "sun"), ("Salir", "exit", "power")],
        4: [("Ajustes", "settings", "gear"), ("Salir", "exit", "power")]}
FIELDS = [("name", "Nombre del juego", "text"), ("console", "Plataforma", "plat"),
          ("emu", "Ejecutable (.exe)", "exe"), ("rom", "ROM / ISO / EBOOT", "rom"), ("cover", "Cargar portada (PC)", "img")]
PLATS = ["PS3", "Wii", "Switch", "Vita", "PC"]
COVERS = os.path.join(BASE, "Caratulas")  # BASE = carpeta real de emu.exe (frozen) o del script
BROWSER_UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
              "Accept-Language": "es-ES,es;q=0.9,en;q=0.8"}
UA = {"User-Agent": "EmuLauncher/1.0 (uso personal)"}
DIAS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
WHITE = (255, 255, 255); PURE = (254, 254, 254); INK = WHITE; PILL = (30, 30, 36, 190); LIGHT = False
exit_t = 0.0; menu_open = False; menu_a = 0.0
MENU = [("PS4", 0), ("PS3", 1), ("PS Vita", 3), ("Nintendo Switch", 2), ("Wii", 4)]


def load_cfg():
    try:
        with open(CFG_PATH, encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        d = {}
    d.setdefault("theme", 0); d.setdefault("dark", False); d.setdefault("games", []); d.setdefault("username", "Usuario"); d.setdefault("username", "Usuario")
    return d


def save():
    try:
        with open(CFG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
    except Exception as ex:
        toast("No se pudo guardar config.json: %s" % ex)


cfg = load_cfg()
screen = None; W = H = 0; full = True; mode = "home"; sel = 0; pos = 0.0; bar = None
cat = 1; cpos = 1.0; ipos = 0.0; xs = [0, 0, 0]; flt = None
sset = 0; fdata = {}; fidx = 0; fedit = None; proc = None; running = True
hits = []; toast_msg = ("", 0); T0 = time.time(); delmode = False; bar_end = 700; pw = 0.0
cs = {"busy": False, "res": [], "msg": "", "surf": [], "sk": None}
media = {"ok": False, "title": "", "artist": "", "pos": 0, "dur": 0, "playing": False, "stamp": 0, "thumb": None}
parts = [(random.random(), random.random(), random.uniform(.5, 2)) for _ in range(70)]


def S(n): return max(1, int(n * H / 1080))
def toast(m):
    global toast_msg
    toast_msg = (m, time.time() + 3.5)
def cons(g): return g.get("console") or "Sin consola"
def games(): return [g for g in cfg["games"] if flt is None or cons(g) == flt]


# ---------------------------------------------------------------- utilidades de dibujo
_f = {}
def font(px, b=False, name="segoeui,arial"):
    k = (px, b, name)
    if k not in _f: _f[k] = pygame.font.SysFont(name, px, bold=b)
    return _f[k]


def txt(s, x, y, sz=30, col=WHITE, b=False, a="l", sh=False, maxw=None, fn="segoeui,arial"):
    s = str(s)
    if col == WHITE: col = INK; sh = sh or INK == WHITE
    if maxw:
        while sz > 14 and font(S(sz), b, fn).size(s)[0] > maxw: sz -= 2
        if font(S(sz), b, fn).size(s)[0] > maxw:
            while len(s) > 3 and font(S(sz), b, fn).size(s + "…")[0] > maxw: s = s[:-1]
            s += "…"
    f = font(S(sz), b, fn)
    img = f.render(s, True, col)
    r = img.get_rect()
    setattr(r, {"l": "midleft", "c": "center", "r": "midright"}[a], (int(x), int(y)))
    if sh:
        sd = f.render(s, True, (0, 0, 0)); sd.set_alpha(110); screen.blit(sd, r.move(S(1) + 1, S(1) + 1))
    screen.blit(img, r)
    return r


def _s(): return screen


def _ss(w, h, col, k):
    s = pygame.Surface((w * k, h * k), pygame.SRCALPHA); s.fill(tuple(col[:3]) + (0,)); return s


def arect(rc, col, r=0, w=0):
    rc = pygame.Rect(rc)
    if rc.w < 1 or rc.h < 1: return
    a = rc.w * rc.h; k = 1 if not r else (4 if a < 30000 else 2 if a < 400000 else 1)
    s = _ss(rc.w, rc.h, col, k); pygame.draw.rect(s, col, s.get_rect(), w * k, border_radius=r * k)
    if k > 1: s = pygame.transform.smoothscale(s, rc.size)
    screen.blit(s, rc.topleft)


def drect(col, rc, w=0, border_radius=0):
    rc = pygame.Rect(rc)
    if border_radius <= 0 or rc.w * rc.h > 400000 or rc.w < 2 or rc.h < 2:
        return pygame.draw.rect(_s(), col, rc, w, border_radius=max(0, border_radius))
    arect(rc, col, border_radius, w)


def aacircle(col, c, r, w=0):
    r = int(r)
    if r <= 0: return
    k = 4 if r < 40 else 3 if r < 100 else 2; sz = r * 2 + 4
    s = _ss(sz, sz, col, k); pygame.draw.circle(s, col, (sz * k // 2, sz * k // 2), r * k, min(r, w) * k if w else 0)
    screen.blit(pygame.transform.smoothscale(s, (sz, sz)), (int(c[0]) - sz // 2, int(c[1]) - sz // 2))


def rmask(w, h, r):
    s = _ss(w, h, WHITE, 2); pygame.draw.rect(s, WHITE + (255,), s.get_rect(), border_radius=r * 2)
    return pygame.transform.smoothscale(s, (w, h))


_g = {}
def grad(c1, c2):
    k = (c1, c2, W, H)
    if k not in _g:
        s = pygame.Surface((W, H))
        for y in range(H):
            t = y / H
            pygame.draw.line(s, [int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3)], (0, y), (W, y))
        _g[k] = s
    return _g[k]


_ov = [None]
def overlay():
    if _ov[0] is None or _ov[0].get_size() != (W, H): _ov[0] = pygame.Surface((W, H), pygame.SRCALPHA)
    _ov[0].fill((0, 0, 0, 0))
    return _ov[0]


def waves(t, n=5, amp=70, alpha=22, base=0.55):
    ov = overlay()
    for i in range(n):
        pts = [(x, H * base + i * S(50) + math.sin(x / S(260) + t * 0.6 + i) * S(amp)) for x in range(0, W + 40, 40)]
        pygame.draw.polygon(ov, (255, 255, 255, alpha), pts + [(W, H), (0, H)])
    screen.blit(ov, (0, 0))


_c = {}
def cover(g, w, h, r=0):
    k = (g.get("cover") or g.get("name"), w, h, r)
    if k in _c: return _c[k]
    out = pygame.Surface((w, h), pygame.SRCALPHA)
    try:
        im = pygame.image.load(g["cover"]).convert_alpha()
        iw, ih = im.get_size(); sc = max(w / iw, h / ih)
        im = pygame.transform.smoothscale(im, (int(iw * sc) + 1, int(ih * sc) + 1))
        out.blit(im, ((w - im.get_width()) // 2, (h - im.get_height()) // 2))
    except Exception:
        c = pygame.Color(0); c.hsva = (zlib.crc32((g.get("name") or "?").encode()) % 360, 55, 62, 100)
        out.fill(c)
        i = font(max(10, h // 2), True).render((g.get("name") or "?")[:1].upper(), True, WHITE)
        out.blit(i, i.get_rect(center=(w // 2, h // 2)))
    if r:
        out.blit(rmask(w, h, r), (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    _c[k] = out
    return out


def status(xr, y, col, sz=30, pill=True):
    s = datetime.datetime.now().strftime("%H:%M"); w = font(S(sz), True).size(s)[0]; hh = S(sz) + S(20)
    if pill: arect((xr - w - S(28), y - hh // 2, w + S(28), hh), PILL, hh // 2)
    txt(s, xr - S(14), y, sz, col, True, "r")


def glyph(k, cx, cy, r, col):
    cx, cy, r = int(cx), int(cy), int(r); w = max(2, int(r * .18)); d = screen
    if k == "gear":
        for i in range(8):
            a = i * math.pi / 4
            pygame.draw.line(d, col, (cx + math.cos(a) * r * .6, cy + math.sin(a) * r * .6),
                             (cx + math.cos(a) * r, cy + math.sin(a) * r), max(2, int(r * .3)))
        aacircle(col, (cx, cy), int(r * .7), w)
    elif k == "pad":
        drect(col, (cx - r, cy - int(r * .55), r * 2, int(r * 1.1)), w, border_radius=int(r * .5))
        pygame.draw.line(d, col, (cx - r * .6, cy), (cx - r * .2, cy), w)
        pygame.draw.line(d, col, (cx - r * .4, cy - r * .2), (cx - r * .4, cy + r * .2), w)
        aacircle(col, (cx + int(r * .35), cy), max(2, int(r * .1)))
        aacircle(col, (cx + int(r * .6), cy - int(r * .12)), max(2, int(r * .1)))
    elif k == "tv":
        drect(col, (cx - r, cy - int(r * .7), r * 2, int(r * 1.3)), w, border_radius=int(r * .15))
        pygame.draw.line(d, col, (cx - r * .5, cy + r * .9), (cx + r * .5, cy + r * .9), w)
    elif k == "theme":
        aacircle(col, (cx, cy), r, w); aacircle(col, (cx, cy), int(r * .5))
    elif k == "sun":
        aacircle(col, (cx, cy), int(r * .45))
        for i in range(8):
            a = i * math.pi / 4
            pygame.draw.line(d, col, (cx + math.cos(a) * r * .7, cy + math.sin(a) * r * .7),
                             (cx + math.cos(a) * r, cy + math.sin(a) * r), w)
    elif k == "trash":
        drect(col, (cx - r * .6, cy - r * .4, r * 1.2, r * 1.4), w, border_radius=3)
        pygame.draw.line(d, col, (cx - r * .85, cy - r * .55), (cx + r * .85, cy - r * .55), w)
        drect(col, (cx - r * .3, cy - r * .9, r * .6, r * .35), w)
    elif k == "power":
        pygame.draw.arc(d, col, (cx - r, cy - r, r * 2, r * 2), math.radians(120), math.radians(420), w)
        pygame.draw.line(d, col, (cx, cy - r), (cx, cy), w)


def legend(items, fg):
    x = W - S(60)
    for letter, label in reversed(items):
        r = txt(label, x, H - S(50), 24, fg, a="r"); x = r.x - S(18)
        aacircle(fg, (x - S(14), H - S(50)), S(15), 2)
        txt(letter, x - S(14), H - S(50), 20, fg, True, "c"); x -= S(60)


# ---------------------------------------------------------------- temas
def th_ps4(t, G):
    if not custom_bg(): screen.blit(grad((0, 55, 145), (0, 112, 209)), (0, 0)); waves(t)
    status(W - S(150), S(58), WHITE)
    rc = pygame.Rect(W - S(120), S(38), S(56), S(40))
    drect(WHITE, (rc.x, rc.y + S(10), rc.w, rc.h - S(10)), 3, border_radius=S(6))
    drect(WHITE, (rc.x + S(16), rc.y, S(24), S(14)), 3, border_radius=4)
    pygame.draw.line(screen, WHITE, (rc.x, rc.centery + S(4)), (rc.right, rc.centery + S(4)), 2)
    hits.append((rc, "set", 0))
    if not G:
        txt("No hay juegos. Pulsa Tab o C para añadir.", W // 2, H // 2, 40, a="c"); return
    big, sm, gap, x0 = S(430), S(210), S(26), S(120); yb = S(250) + big
    g = G[sel]; bx, by = x0, yb - big
    screen.blit(cover(g, big, big), (bx, by))
    w = S(4) + int(S(3) * (1 + math.sin(t * 4)) / 2)
    drect(WHITE, (bx - w, by - w, big + 2 * w, big + 2 * w), w)
    hits.append((pygame.Rect(bx, by, big, big), "game", sel))
    tx = bx + big + S(50)
    txt(g["name"], tx, by + S(50), 48, WHITE, True, maxw=S(390), sh=True)
    txt(g.get("console", ""), tx, by + S(110), 28, (190, 215, 255))
    btn = pygame.Rect(tx, by + big - S(64), S(250), S(60))
    arect(btn, (255, 255, 255, 50), S(30)); drect(WHITE, btn, 2, border_radius=S(30))
    txt("Iniciar", btn.centerx, btn.centery, 30, WHITE, True, "c")
    x2 = tx + S(400); old = screen.get_clip(); screen.set_clip(pygame.Rect(x2 - S(10), 0, W, H))
    for i in range(sel + 1, min(len(G), sel + 12)):
        x = x2 + (i - sel - 1 + (sel - pos)) * (sm + gap)
        screen.blit(cover(G[i], sm, sm), (int(x), yb - sm)); hits.append((pygame.Rect(int(x), yb - sm, sm, sm), "game", i))
    screen.set_clip(old)
    legend([("A", "Iniciar"), ("X", "Ajustes")], WHITE)


def xmb_items(c):
    if c == 0:
        return [("Biblioteca y ajustes", "Agregar, editar o eliminar juegos", "settings"),
                ("Cambiar tema", "Siguiente tema visual", "theme"), ("Salir", "Cerrar el launcher", "exit")]
    if c == 1:
        return [(g["name"], "%s · %s" % (cons(g), os.path.basename(g.get("emu", ""))), g) for g in games()]
    cs = sorted({cons(g) for g in cfg["games"]})
    return [("Todas", "Mostrar todos los juegos", None)] + [
        (c_, "%d juego(s)" % sum(1 for g in cfg["games"] if cons(g) == c_), c_) for c_ in cs]


def th_ps3(t, G):
    cb = custom_bg()
    if not cb: screen.blit(grad((6, 14, 44), (10, 70, 140)), (0, 0))
    ov = overlay()
    for k in range(0 if cb else 4):
        up, dn = [], []
        for x in range(0, W + 40, 40):
            y = H * .58 + math.sin(x / S(320) + t * .45 + k * .9) * S(95) + math.sin(x / S(150) - t * .7 + k) * S(22) + k * S(14)
            up.append((x, y)); dn.append((x, y + S(46) + k * S(6)))
        pygame.draw.polygon(ov, (255, 255, 255, 16 + k * 4), up + dn[::-1])
    for p in parts:
        x = (p[0] * W + t * p[2] * 30) % W; y = (p[1] * H - t * p[2] * 12) % H
        pygame.draw.circle(ov, (255, 255, 255, int(40 + 40 * math.sin(t + p[0] * 9))), (int(x), int(y)), max(1, int(p[2] * S(2.5))))
    screen.blit(ov, (0, 0)); status(W - S(92), S(60), WHITE)
    names, kinds = ["Ajustes", "Juegos", "Consolas"], ["gear", "pad", "tv"]
    for i in range(3):
        b = max(.35, 1 - abs(i - cpos) * .6)
        glyph(kinds[i], S(430) + (i - cpos) * S(250), S(240), S(44), (int(255 * b),) * 3)
    ix = S(430) + (cat - cpos) * S(250)
    txt(names[cat] + ("  (%s)" % flt if flt and cat == 1 else ""), ix, S(325), 30, WHITE, a="c")
    items = xmb_items(cat); base = H * .52
    if not items:
        txt("Sin juegos. Pulsa Tab o C para añadir.", ix + S(100), base, 30); return
    for i, (ti, sub, pl) in enumerate(items):
        d = i - ipos; y = base + d * S(120)
        if y < S(390) or y > H + S(80): continue
        near = max(0, 1 - abs(d)); size = int(S(80) + S(60) * near)
        screen.blit(cover(pl if cat == 1 else {"name": ti}, size, size, S(10)), (int(ix - size // 2), int(y - size // 2)))
        if near > .9: drect(WHITE, (ix - size // 2, y - size // 2, size, size), 2, border_radius=S(10))
        tx = ix + size // 2 + S(26)
        txt(ti, tx, y - S(10) * near, 26 + int(22 * near), (int(120 + 135 * near),) * 3, near > .5, maxw=W - tx - S(40))
        if near > .5: txt(sub, tx, y + S(32), 22, (170, 200, 235), maxw=W - tx - S(40))


def th_switch(t, G):
    dark = not is_light(); bg = (45, 45, 45) if dark else (235, 235, 235); fg = (235, 235, 235) if dark else (45, 45, 45)
    if not custom_bg(): screen.fill(bg)
    status(W - S(95), S(62), fg)
    sz, gap, y = S(320), S(44), int(H * .30)
    if not G: txt("No hay juegos. Pulsa Tab o C para añadir.", W // 2, H // 2, 38, fg, a="c")
    for i, g in enumerate(G):
        x = int(W / 2 - sz / 2 + (i - pos) * (sz + gap))
        if x > W or x + sz < 0: continue
        rc = pygame.Rect(x, y, sz, sz); screen.blit(cover(g, sz, sz, S(8)), rc.topleft); hits.append((rc, "game", i))
        if i == sel and bar is None:
            w = S(6) + int(S(3) * math.sin(t * 5))
            arect(rc.inflate(S(36), S(36)), (0, 195, 227, 50), S(18))
            drect((0, 195, 227), rc.inflate(S(16), S(16)), w, border_radius=S(12))
            txt(g["name"], x, y - S(38), 34, fg, True, maxw=sz + gap)
    bars = BARS[2]
    for j, (lab, _, gl) in enumerate(bars):
        cx, cy = int(W / 2 + (j - 1.5) * S(130)), H - S(130)
        aacircle((255, 255, 255) if not dark else (75, 75, 75), (cx, cy), S(40))
        glyph(gl, cx, cy, S(18), fg); hits.append((pygame.Rect(cx - S(40), cy - S(40), S(80), S(80)), "bar", j))
        if bar == j:
            aacircle((0, 195, 227), (cx, cy), S(46), S(5)); txt(lab, cx, cy + S(66), 22, fg, a="c")
    legend([("A", "Iniciar"), ("X", "Ajustes")], fg)


def th_vita(t, G):
    if not custom_bg(): screen.blit(grad((0, 100, 220), (70, 215, 240)), (0, 0)); waves(t, 4, 60, 30, .6)
    drect((0, 0, 0), (0, 0, W, S(40))); status(W - S(95), S(20), PURE, 22, False)
    if not G: txt("No hay juegos. Pulsa Tab o C para añadir.", W // 2, H // 2, 38, a="c"); return
    cols, d, cw, chh = 5, S(170), S(300), S(285); page = sel // 15; gx = (W - cols * cw) // 2
    for k, i in enumerate(range(page * 15, min(len(G), page * 15 + 15))):
        r, c = divmod(k, cols); cx = gx + c * cw + cw // 2; cy = S(150) + r * chh + d // 2
        on = i == sel; dd = int(d * 1.16) if on else d
        sh = pygame.Surface((dd, S(30)), pygame.SRCALPHA); pygame.draw.ellipse(sh, (0, 0, 0, 70), sh.get_rect())
        screen.blit(sh, (cx - dd // 2, cy + dd // 2 - S(8)))
        screen.blit(cover(G[i], dd, dd, dd // 2), (cx - dd // 2, cy - dd // 2))
        gl = pygame.Surface((dd, dd), pygame.SRCALPHA)
        pygame.draw.ellipse(gl, (255, 255, 255, 80), (int(dd * .08), int(dd * .03), int(dd * .84), int(dd * .5)))
        screen.blit(gl, (cx - dd // 2, cy - dd // 2))
        aacircle(WHITE, (cx, cy), dd // 2, 4 if on else 2)
        if on: aacircle((255, 255, 255), (cx, cy), dd // 2 + S(6) + int(S(4) * math.sin(t * 5)), 2)
        txt(G[i]["name"], cx, cy + dd // 2 + S(26), 24, WHITE, a="c", sh=True, maxw=cw - S(20))
        hits.append((pygame.Rect(cx - dd // 2, cy - dd // 2, dd, dd), "game", i))
    btn = pygame.Rect(W // 2 - S(150), H - S(120), S(300), S(70))
    arect(btn, (255, 255, 255, 215), S(35)); drect(WHITE, btn, 3, border_radius=S(35))
    txt("Iniciar", btn.centerx, btn.centery, 32, (0, 110, 200), True, "c"); hits.append((btn, "game", sel))
    if len(G) > 15: txt("Página %d/%d" % (page + 1, (len(G) - 1) // 15 + 1), W - S(60), H - S(110), 24, a="r")


_wb = {}
def th_wii(t, G):
    if (W, H) not in _wb:
        s = pygame.Surface((W, H)); s.fill((250, 250, 250))
        for y in range(0, H, S(7)): pygame.draw.line(s, (240, 240, 242), (0, y), (W, y), max(1, S(2)))
        _wb[(W, H)] = s
    if not custom_bg(): screen.blit(_wb[(W, H)], (0, 0))
    cw, ch, gp = S(340), S(190), S(36); gx = (W - (4 * cw + 3 * gp)) // 2; gy = S(60); page = sel // 12; blue = (52, 190, 237)
    for k in range(12):
        i = page * 12 + k; r, c = divmod(k, 4); rc = pygame.Rect(gx + c * (cw + gp), gy + r * (ch + gp), cw, ch)
        if i < len(G):
            screen.blit(cover(G[i], cw, ch, S(30)), rc.topleft); hits.append((rc, "game", i))
            if i == sel and bar is None: drect(blue, rc.inflate(S(14), S(14)), S(7), border_radius=S(36))
            else: arect(rc, (0, 0, 0, 40), S(30), 2)
        else:
            arect(rc, (190, 195, 200, 90), S(30)); txt("Wii", rc.centerx, rc.centery, 44, (205, 208, 214), True, "c")
    if G and bar is None:
        ib = pygame.Rect(gx, gy + 3 * ch + 2 * gp + S(24), 4 * cw + 3 * gp, S(80))
        arect(ib, (255, 255, 255, 235), S(40)); drect(blue, ib, 3, border_radius=S(40))
        txt(G[sel]["name"], ib.x + S(36), ib.centery, 34, (70, 80, 95), True, maxw=ib.w - S(360))
        bt = pygame.Rect(ib.right - S(270), ib.y + S(10), S(250), S(60))
        drect(blue, bt, border_radius=S(30)); txt("Comenzar", bt.centerx, bt.centery, 30, WHITE, True, "c")
        hits.append((ib, "game", sel))
    pygame.draw.ellipse(screen, (200, 205, 212), (-int(W * .12), H - S(158), int(W * 1.24), S(700)))
    pygame.draw.ellipse(screen, (226, 230, 234), (-int(W * .12), H - S(150), int(W * 1.24), S(700)))
    for j, (lab, _, gl) in enumerate(BARS[4]):
        cx, cy = (bar_end + S(100) if j == 0 else W - S(170)), H - S(80)
        aacircle(WHITE, (cx, cy), S(62)); aacircle((185, 190, 198), (cx, cy), S(62), 4)
        glyph(gl, cx, cy - S(12), S(20), (52, 150, 200)); txt(lab, cx, cy + S(32), 20, (90, 100, 115), a="c")
        if bar == j: aacircle(blue, (cx, cy), S(66), S(6))
        hits.append((pygame.Rect(cx - S(62), cy - S(62), S(124), S(124)), "bar", j))
    n = datetime.datetime.now()
    txt(n.strftime("%H:%M"), W // 2, H - S(95), 64, INK, True, "c", fn="consolas,couriernew")
    txt("%s %d/%d" % (DIAS[n.weekday()], n.day, n.month), W // 2, H - S(40), 26, INK, a="c", fn="consolas,couriernew")
    if len(G) > 12: txt("%d/%d" % (page + 1, (len(G) - 1) // 12 + 1), W - S(60), gy + S(10), 22, INK, a="r")


TH_FN = [th_ps4, th_ps3, th_switch, th_vita, th_wii]


# ---------------------------------------------------------------- elementos globales (todos los temas)
def fmt(s):
    s = int(max(0, s)); return "%02d:%02d" % (s // 60, s % 60)


def square(im):
    w, h = im.get_size(); s = min(w, h)
    return im.subsurface(((w - s) // 2, (h - s) // 2, s, s)).copy()


def circ(im, d):
    im = pygame.transform.smoothscale(im.convert_alpha(), (d, d))
    im.blit(rmask(d, d, d // 2), (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    return im


def fill_surf(im, w, h):
    iw, ih = im.get_size(); sc = max(w / iw, h / ih)
    im = pygame.transform.smoothscale(im, (int(iw * sc) + 1, int(ih * sc) + 1))
    out = pygame.Surface((w, h)); out.blit(im, ((w - im.get_width()) // 2, (h - im.get_height()) // 2))
    return out


_lum = {}
def is_light():
    p = cfg.get("bg", {}).get(str(cfg["theme"]))
    if p:
        k = (p, W, H)
        if k not in _lum:
            sf = _bgc.get(k)
            if sf is None: return cfg["theme"] == 4
            c = pygame.transform.average_color(sf); _lum[k] = (.2126 * c[0] + .7152 * c[1] + .0722 * c[2]) > 150
        return _lum[k]
    return cfg["theme"] == 4 or (cfg["theme"] == 2 and not cfg["dark"])


_bgc = {}
def custom_bg():
    p = cfg.get("bg", {}).get(str(cfg["theme"]))
    if not p: return False
    k = (p, W, H)
    if k not in _bgc:
        try: _bgc[k] = fill_surf(pygame.image.load(p).convert(), W, H)
        except Exception: _bgc[k] = None
    if _bgc[k] is None: return False
    screen.blit(_bgc[k], (0, 0)); return True


def toggle_bg():
    bgs = cfg.setdefault("bg", {}); k = str(cfg["theme"])
    if bgs.get(k): bgs.pop(k)
    else:
        v = ask("img", "Imagen de fondo")
        if v: bgs[k] = v
    save(); _bgc.clear(); _lum.clear()


_av = {}
def draw_avatar():
    cx, cy, r = S(90), S(70), S(34); k = (cfg.get("avatar"), r)
    if k not in _av:
        try: _av[k] = circ(square(pygame.image.load(cfg["avatar"]).convert_alpha()), r * 2)
        except Exception:
            s = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA); s.fill((230, 70, 70, 255))
            f = font(r, True).render("P", True, WHITE); s.blit(f, f.get_rect(center=(r, r)))
            s.blit(rmask(r * 2, r * 2, r), (0, 0), special_flags=pygame.BLEND_RGBA_MIN); _av[k] = s
    screen.blit(_av[k], (cx - r, cy - r)); aacircle(INK, (cx, cy), r, 3)
    hits.append((pygame.Rect(cx - r, cy - r, r * 2, r * 2), "avatar", 0))


def pick_avatar():
    v = ask("img", "Foto de perfil")
    if v: cfg["avatar"] = v; _av.clear(); save()


def spotify_title():
    try:
        u, k = ctypes.windll.user32, ctypes.windll.kernel32; k.OpenProcess.restype = ctypes.c_void_p; res = []

        @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        def cb(h, _):
            n = u.GetWindowTextLengthW(h)
            if n and u.IsWindowVisible(h):
                b = ctypes.create_unicode_buffer(n + 1); u.GetWindowTextW(h, b, n + 1); pid = ctypes.c_ulong()
                u.GetWindowThreadProcessId(h, ctypes.byref(pid)); hp = k.OpenProcess(0x1000, False, pid.value)
                if hp:
                    nb = ctypes.create_unicode_buffer(520); sz = ctypes.c_ulong(520)
                    k.QueryFullProcessImageNameW(ctypes.c_void_p(hp), 0, nb, ctypes.byref(sz)); k.CloseHandle(ctypes.c_void_p(hp))
                    if nb.value.lower().endswith("spotify.exe") and " - " in b.value: res.append(b.value)
            return True
        u.EnumWindows(cb, 0)
        return res[0] if res else None
    except Exception: return None


def media_fallback():
    """Sin winsdk: lee 'Artista - Canción' del título de la ventana de Spotify (sin portada ni progreso)."""
    while running:
        s = spotify_title()
        if s: a, _, ti = s.partition(" - "); media.update(ok=True, title=ti, artist=a, dur=0, pos=0, playing=True, thumb=None)
        else: media["ok"] = False
        time.sleep(2)


def media_thread():
    try:
        import asyncio
        from winsdk.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as M
        from winsdk.windows.storage.streams import DataReader
    except Exception:
        return media_fallback()

    async def run():
        mgr = await M.request_async(); last = None
        while running:
            s = mgr.get_current_session(); p = None
            if s is None: media["ok"] = False
            else:
                try:
                    p = await s.try_get_media_properties_async(); media.update(ok=True, title=p.title or "", artist=p.artist or "")
                except Exception: media["ok"] = False
                try:
                    tl = s.get_timeline_properties()
                    media.update(dur=(tl.end_time - tl.start_time).total_seconds(), pos=(tl.position - tl.start_time).total_seconds(), stamp=time.time())
                except Exception: pass
                try: media["playing"] = int(s.get_playback_info().playback_status) == 4
                except Exception: pass
                if p is not None:
                    key = (p.title, p.artist)
                    if key != last: media["thumb"] = None
                    if p.thumbnail and (key != last or media["thumb"] is None):
                        try:
                            st = await p.thumbnail.open_read_async(); rd = DataReader(st); await rd.load_async(st.size)
                            buf = bytearray(st.size); rd.read_bytes(buf); media["thumb"] = bytes(buf)
                        except Exception: pass
                    last = key if media["thumb"] is not None or not p.thumbnail else None
            await asyncio.sleep(1)
    try: asyncio.run(run())
    except Exception: media_fallback()


def media_key(vk):
    try:
        u = ctypes.windll.user32; u.keybd_event(vk, 0, 0, 0); u.keybd_event(vk, 0, 2, 0)
    except Exception: pass


def tri(cx, cy, s, col, left=False):
    k = -1 if left else 1
    pygame.draw.polygon(screen, col, [(cx - k * s * .6, cy - s), (cx - k * s * .6, cy + s), (cx + k * s * .8, cy)])


_md = {"ang": 0.0, "lt": 0.0, "k": None, "im": None, "dk": None, "disc": None}


def load_img(b):
    try: return pygame.image.load(io.BytesIO(b)).convert_alpha()
    except Exception:
        from PIL import Image
        im = Image.open(io.BytesIO(b)).convert("RGBA")
        return pygame.image.fromstring(im.tobytes(), im.size, "RGBA").convert_alpha()


def vinyl(d):
    k = 4; s = pygame.Surface((d * k, d * k), pygame.SRCALPHA); s.fill((20, 20, 24, 0)); c = d * k // 2
    pygame.draw.circle(s, (22, 22, 26, 255), (c, c), c)
    for f in (.92, .8, .68, .56): pygame.draw.circle(s, (50, 50, 58, 255), (c, c), int(c * f), k // 2)
    pygame.draw.circle(s, (30, 215, 96, 255), (c, c), int(c * .34))
    pygame.draw.arc(s, (255, 255, 255, 80), (int(c * .1), int(c * .1), int(c * 1.8), int(c * 1.8)), .5, 1.2, k * 3)
    pygame.draw.circle(s, (12, 12, 14, 255), (c, c), max(2, int(c * .07)))
    return pygame.transform.smoothscale(s, (d, d))


def marq(s, x, y, sz, mw, t, b=False):
    w = font(S(sz), b).size(s)[0]
    if w <= mw: return txt(s, x, y, sz, WHITE, b)
    old = screen.get_clip(); screen.set_clip(pygame.Rect(x, y - S(sz), mw, S(sz) * 2)); off = (t * S(35)) % (w + S(50))
    txt(s, x - off, y, sz, WHITE, b); txt(s, x - off + w + S(50), y, sz, WHITE, b); screen.set_clip(old)


def draw_player(t):
    w, h = S(580), S(80); rc = pygame.Rect((W - w) // 2, S(14), w, h)
    arect(rc, PILL, h // 2); arect(rc, INK + (70,), h // 2, 2)
    d = h - S(14); cx, cy = rc.x + S(7) + d // 2, rc.centery; mx, my = pygame.mouse.get_pos(); ok = media["ok"]
    th = media["thumb"] if ok else None
    if _md["k"] != th:
        _md["k"] = th; _md["im"] = None
        if th:
            try: _md["im"] = square(load_img(th))
            except Exception: pass
    if ok and media["playing"]: _md["ang"] = (_md["ang"] + (t - _md["lt"]) * 45) % 360
    _md["lt"] = t; im = _md["im"]
    key = ("c", id(im), d) if im is not None else ("v", d)
    if _md["dk"] != key: _md["dk"] = key; _md["disc"] = circ(im, d) if im is not None else vinyl(d)
    rot = pygame.transform.rotozoom(_md["disc"], -_md["ang"], 1); screen.blit(rot, rot.get_rect(center=(cx, cy)))
    if im is not None: aacircle((20, 20, 25), (cx, cy), max(3, d // 10))
    aacircle(INK, (cx, cy), d // 2, 2)
    tx = cx + d // 2 + S(16); bx = rc.right - S(150); mw = bx - tx; has = ok and media["title"]
    marq(media["title"] if has else "Nada reproduciéndose", tx, rc.y + S(24), 22, mw, t, True)
    marq(media["artist"] if has else "Abre Spotify o cualquier reproductor", tx, rc.y + S(48), 17, mw, t)
    dur = media["dur"] if ok else 0
    if dur:
        p = min(media["pos"] + ((time.time() - media["stamp"]) if media["playing"] else 0), dur)
        by = rc.bottom - S(11); bw = mw - S(100)
        pygame.draw.line(screen, (130, 130, 140), (tx, by), (tx + bw, by), S(4))
        pygame.draw.line(screen, (30, 215, 96), (tx, by), (tx + int(bw * p / dur), by), S(4))
        txt("%s / %s" % (fmt(p), fmt(dur)), tx + bw + S(10), by, 14, WHITE)
    for i in range(3):
        x_, y_ = rc.right - S(112) + i * S(42), rc.centery; r = S(17); s = S(7)
        br = pygame.Rect(x_ - r, y_ - r, r * 2, r * 2); hits.append((br, "media", i))
        if br.collidepoint(mx, my): arect(br, (0, 195, 227, 110), r)
        if i == 1:
            if media["playing"]:
                for o in (-S(5), S(2)): drect(INK, (x_ + o, y_ - s, S(4), s * 2))
            else: tri(x_, y_, s, INK)
        else:
            tri(x_ + (S(2) if i == 0 else -S(2)), y_, s, INK, i == 0)
            drect(INK, (x_ - s - S(3) if i == 0 else x_ + s, y_ - s, S(3), s * 2))


rmenu_open = False; rmenu_a = 0.0

def set_rmenu(v):
    global rmenu_open
    rmenu_open = v

def edit_username():
    v = ask("text", "Nombre de usuario", cfg.get("username", "Usuario"))
    if v and v.strip():
        cfg["username"] = v.strip()
        save()

def draw_right_drawer():
    global rmenu_a, screen
    rmenu_a += ((1.0 if rmenu_open else 0.0) - rmenu_a) * .3
    mx, my = pygame.mouse.get_pos()
    br = pygame.Rect(W - S(74), S(38), S(48), S(48))
    arect(br, (0, 195, 227, 130) if br.collidepoint(mx, my) or rmenu_open else PILL, S(14))
    arect(br, INK + (70,), S(14), 2)
    for k in (-1, 0, 1):
        y_l = br.centery + k * S(9)
        pygame.draw.line(screen, INK, (br.x + S(12), y_l), (br.right - S(12), y_l), max(2, S(3)))
    hits.append((br, "rbtn", 0))
    if rmenu_a < .02: return
    w, h = S(280), S(168)
    x = W - int((w + S(26)) * rmenu_a)
    y = S(98)
    rows = []
    tmp = pygame.Surface((w, h), pygame.SRCALPHA); real = screen; screen = tmp
    try:
        arect((0, 0, w, h), (255, 255, 255, 238) if LIGHT else (24, 28, 44, 238), S(22))
        arect((0, 0, w, h), INK + (90,), S(22), 2)
        for i, lab in enumerate(["+ Agregar juego", "Opciones"]):
            rc = pygame.Rect(S(16), S(20) + i * S(68), w - S(32), S(54))
            ab = rc.move(x, y); on = ab.collidepoint(mx, my)
            if on: arect(rc, (0, 195, 227, 120), S(14))
            txt(lab, rc.x + S(18), rc.centery, 24, WHITE, True, maxw=rc.w - S(36))
            rows.append((ab, i))
    finally:
        screen = real
    tmp.set_alpha(int(255 * rmenu_a)); screen.blit(tmp, (x, y))
    if rmenu_open:
        hits.append((pygame.Rect(x, y, w, h), "rmenu", 0))
        for ab, i in rows: hits.append((ab, "rrow", i))

rmenu_open = False; rmenu_a = 0.0

def set_rmenu(v):
    global rmenu_open
    rmenu_open = v

def edit_username():
    v = ask("text", "Nombre de usuario", cfg.get("username", "Usuario"))
    if v and v.strip():
        cfg["username"] = v.strip()
        save()

def draw_right_drawer():
    global rmenu_a, screen
    rmenu_a += ((1.0 if rmenu_open else 0.0) - rmenu_a) * .3
    mx, my = pygame.mouse.get_pos()
    br = pygame.Rect(W - S(74), S(38), S(48), S(48))
    arect(br, (0, 195, 227, 130) if br.collidepoint(mx, my) or rmenu_open else PILL, S(14))
    arect(br, INK + (70,), S(14), 2)
    for k in (-1, 0, 1):
        y_l = br.centery + k * S(9)
        pygame.draw.line(screen, INK, (br.x + S(12), y_l), (br.right - S(12), y_l), max(2, S(3)))
    hits.append((br, "rbtn", 0))
    if rmenu_a < .02: return
    w, h = S(280), S(168)
    x = W - int((w + S(26)) * rmenu_a)
    y = S(98)
    rows = []
    tmp = pygame.Surface((w, h), pygame.SRCALPHA); real = screen; screen = tmp
    try:
        arect((0, 0, w, h), (255, 255, 255, 238) if LIGHT else (24, 28, 44, 238), S(22))
        arect((0, 0, w, h), INK + (90,), S(22), 2)
        for i, lab in enumerate(["+ Agregar juego", "Opciones"]):
            rc = pygame.Rect(S(16), S(20) + i * S(68), w - S(32), S(54))
            ab = rc.move(x, y); on = ab.collidepoint(mx, my)
            if on: arect(rc, (0, 195, 227, 120), S(14))
            txt(lab, rc.x + S(18), rc.centery, 24, WHITE, True, maxw=rc.w - S(36))
            rows.append((ab, i))
    finally:
        screen = real
    tmp.set_alpha(int(255 * rmenu_a)); screen.blit(tmp, (x, y))
    if rmenu_open:
        hits.append((pygame.Rect(x, y, w, h), "rmenu", 0))
        for ab, i in rows: hits.append((ab, "rrow", i))

def start_exit():
    global exit_t
    if not exit_t: exit_t = time.time()


def set_menu(v):
    global menu_open
    menu_open = v


def menu_pick(i):
    set_menu(False)
    if i == -1: edit_username()
    elif i == -1: edit_username()
    elif i == 0: pick_avatar()
    else: set_theme(MENU[i - 1][1])


def draw_avatar_menu(); draw_right_drawer(); draw_right_drawer():
    global menu_a, screen
    menu_a += ((1.0 if menu_open else 0.0) - menu_a) * .3
    if menu_a < .02: return
    w, h = S(330), S(420); x, y = S(40), S(118) + int((1 - menu_a) * S(14)); mx, my = pygame.mouse.get_pos(); rows = []
    tmp = pygame.Surface((w, h), pygame.SRCALPHA); real = screen; screen = tmp
    try:
        arect((0, 0, w, h), (255, 255, 255, 228) if LIGHT else (24, 28, 44, 228), S(26)); arect((0, 0, w, h), INK + (90,), S(26), 2)
        ur = pygame.Rect(S(16), S(16), w - S(32), S(48)); u_ab = ur.move(x, y); arect(ur, (0, 195, 227, 90) if u_ab.collidepoint(mx, my) else (255, 255, 255, 18), S(12)); txt(cfg.get("username", "Usuario") + "  ✎", S(28), S(40), 28, WHITE, True, maxw=w - S(56)); rows.append((u_ab, -1))
        for i, lab in enumerate(["Cambiar foto de perfil"] + [n for n, _ in MENU]):
            rc = pygame.Rect(S(16), S(84) + i * S(54) + (S(10) if i else 0), w - S(32), S(46))
            ab = rc.move(x, y); on = ab.collidepoint(mx, my); cur = i > 0 and MENU[i - 1][1] == cfg["theme"]
            if on or cur: arect(rc, (0, 195, 227, 110 if on else 70), S(14))
            txt(lab, rc.x + S(16), rc.centery, 22, WHITE, bool(cur), maxw=rc.w - S(32)); rows.append((ab, i))
    finally:
        screen = real
    tmp.set_alpha(int(255 * menu_a)); screen.blit(tmp, (x, y))
    if menu_open:
        hits.append((pygame.Rect(x, y, w, h), "menu", 0))
        for ab, i in rows: hits.append((ab, "mrow", i))


def gbar_do(i):
    global delmode, running
    if i == 0: start_exit()
    elif i == 1: delmode = not delmode
    elif i == 2: open_settings()
    else: open_form(None)


def del_game(g):
    if confirm("¿Eliminar '%s'?" % g["name"]):
        cfg["games"].remove(g); save(); _c.clear()


def draw_actionbar(t):
    global pw, bar_end
    mx, my = pygame.mouse.get_pos(); r = S(26); y = H - S(46); x = S(30)
    pr = pygame.Rect(x, y - r, r * 2 + int(S(84) * pw), r * 2); hov = pr.collidepoint(mx, my)
    pw += ((1.0 if hov else 0.0) - pw) * .25
    arect(pr, (210, 45, 55, 235) if hov else PILL, r); glyph("power", x + r, y, r * .5, PURE if hov else INK)
    if pw > .6: txt("Salir", x + r * 2 + S(6), y, 24, PURE, True)
    hits.append((pr, "gbar", 0)); x = pr.right + S(14)
    tr = pygame.Rect(x, y - r, r * 2, r * 2)
    arect(tr, (210, 45, 55, 235) if delmode else PILL, r); glyph("trash", tr.centerx, y, r * .5, PURE if delmode else INK)
    hits.append((tr, "gbar", 1)); x = tr.right + S(14)
    for i, lab in ((2, "Configuración"), (3, "+ Agregar Juego")):
        br = pygame.Rect(x, y - r, font(S(24), True).size(lab)[0] + S(44), r * 2)
        arect(br, (0, 195, 227, 140) if br.collidepoint(mx, my) else PILL, r)
        txt(lab, br.centerx, y, 24, WHITE, True, "c"); hits.append((br, "gbar", i)); x = br.right + S(14)
    bar_end = x
    if delmode:
        txt("MODO BORRAR: clic en un juego (o Enter) para eliminarlo", W // 2, S(118), 24, (255, 120, 120), True, "c", sh=True)
        seen = set()
        for rc, kind, i in list(hits):
            if kind == "game" and i not in seen:
                seen.add(i); c = (rc.right - S(8), rc.y + S(8))
                aacircle((220, 40, 50), c, S(18)); glyph("trash", c[0], c[1], S(8), WHITE)


def _get(url, hdr=None, timeout=8):
    h = dict(BROWSER_UA); h.update(hdr or {})
    return urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout).read()


def _valid_img(b):
    if len(b) < 2000: return False
    try:
        from PIL import Image
    except ImportError:
        return True
    try:
        im = Image.open(io.BytesIO(b)); im.load(); return min(im.size) >= 80
    except Exception: return False


def _urls_ddg(q):
    h = _get("https://duckduckgo.com/?" + urllib.parse.urlencode({"q": q, "iax": "images", "ia": "images"})).decode("utf-8", "ignore")
    m = re.search(r'vqd=["\']?([\d-]+)', h)
    if not m: return []
    d = json.loads(_get("https://duckduckgo.com/i.js?" + urllib.parse.urlencode(
        {"l": "us-en", "o": "json", "q": q, "vqd": m.group(1), "f": ",,,,,", "p": "1"}), {"Referer": "https://duckduckgo.com/"}))
    return [r.get("thumbnail") or r.get("image") for r in d.get("results", [])]


def _urls_bing(q):
    h = _get("https://www.bing.com/images/search?" + urllib.parse.urlencode({"q": q, "form": "HDRSC2"})).decode("utf-8", "ignore")
    return [_html.unescape(u) for u in re.findall(r'turl&quot;:&quot;(.*?)&quot;', h) + re.findall(r'"turl":"(.*?)"', h)]


def _urls_itunes(q):
    d = json.loads(_get("https://itunes.apple.com/search?" + urllib.parse.urlencode({"term": q, "entity": "software", "limit": 8})))
    return [r.get("artworkUrl512") or r.get("artworkUrl100") for r in d.get("results", [])]


def _urls_wiki(q):
    d = json.loads(_get("https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode({
        "action": "query", "generator": "search", "gsrsearch": q, "gsrlimit": 8, "prop": "pageimages",
        "piprop": "thumbnail", "pithumbsize": 400, "format": "json"})))
    pages = sorted(d.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
    return [p.get("thumbnail", {}).get("source") for p in pages]


def _urls_google(q):
    h = _get("https://google.com?" + urllib.parse.urlencode({"q": q, "tbm": "isch", "hl": "es", "safe": "off"})).decode("utf-8", "ignore")
    urls = re.findall(r'\["(https?://[^"]+\.(?:jpg|jpeg|png|webp)[^"]*)",\d+,\d+\]', h, re.I)
    if not urls:
        urls = [u for u in re.findall(r'https?://[^"\'\s<>]+\.(?:jpg|jpeg|png|webp)', h, re.I) if "gstatic.com" not in u and "google.com" not in u]
    return urls


def cover_search(name, plat):
    q = "%s %s caratula cover" % (name.strip(), plat.strip())
    out, seen = [], set()
    try: urls = _urls_google(q)
    except Exception: urls = []
    for u in urls:
        if len(out) >= 5: break
        if not u or u in seen: continue
        seen.add(u)
        try:
            b = _get(u)
            if _valid_img(b): out.append(("Google", b))
        except Exception: pass
    cs.update(res=out, msg="" if out else "Sin resultados en Google. Puedes cargar una imagen desde la PC.")
    cs["busy"] = False



def start_search(name, plat):
    if cs["busy"]: return
    if not name.strip(): return toast("Escribe primero el nombre del juego")
    try: os.makedirs(COVERS, exist_ok=True)
    except Exception: pass
    cs.update(busy=True, res=[], msg="", surf=[], sk=None)
    threading.Thread(target=cover_search, args=(name, plat), daemon=True).start()


def pick_thumb(i):
    try:
        lab, b = cs["res"][i]; os.makedirs(COVERS, exist_ok=True)
        nm = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", fdata.get("name") or "cover").strip().rstrip(".") or "cover"
        p = os.path.join(COVERS, nm + "_caratula.png")
        try:
            from PIL import Image
            Image.open(io.BytesIO(b)).convert("RGB").save(p, "PNG", optimize=True)
        except ImportError:
            with open(p, "wb") as f: f.write(b)
        fdata["cover"] = p; _c.clear()
        if fedit is not None: cfg["games"][fedit]["cover"] = p; save()
        toast("Carátula guardada: Caratulas/" + os.path.basename(p))
    except Exception as ex: toast("No se pudo guardar: %s" % ex)


def draw_thumbs():
    px = S(110) + int(W * .55) + S(40); g_ = S(14); res = list(cs["res"]); mx, my = pygame.mouse.get_pos()
    tw = max(S(50), (W - px - S(90) - 4 * g_) // 5); thh = int(tw * 1.35)
    txt("Buscando..." if cs["busy"] else ("Elige una carátula:" if res else cs["msg"]), px, S(190), 24, (190, 215, 255), maxw=W - px - S(60))
    k = (tw, thh, len(res))
    if cs["sk"] != k:
        cs["surf"] = []
        for _, b in res:
            try: cs["surf"].append(fill_surf(load_img(b), tw, thh))
            except Exception: cs["surf"].append(pygame.Surface((tw, thh)))
        cs["sk"] = k
    for i, s in enumerate(cs["surf"]):
        r_, c_ = divmod(i, 5); rc = pygame.Rect(px + c_ * (tw + g_), S(230) + r_ * (thh + S(44)), tw, thh)
        on = rc.collidepoint(mx, my); screen.blit(s, rc.topleft)
        drect((0, 195, 227) if on else WHITE, rc, 4 if on else 1)
        txt(res[i][0], rc.x, rc.bottom + S(16), 15, (200, 215, 240), maxw=tw); hits.append((rc, "thumb", i))


def cycle_plat(d=1):
    c = fdata.get("console")
    fdata["console"] = PLATS[(PLATS.index(c) + d) % len(PLATS)] if c in PLATS else PLATS[0]


# ---------------------------------------------------------------- ajustes y formulario
def draw_settings(t):
    screen.blit(grad((10, 16, 36), (26, 44, 92)), (0, 0))
    txt("Configuración", S(110), S(80), 52, b=True)
    txt("Tema: %s    (<  >  /  T  /  1-5)" % THEMES[cfg["theme"]], S(110), S(140), 26, (150, 190, 240))
    rows = ["%s   ·   %s" % (g["name"], g.get("console", "")) for g in cfg["games"]] + ["+  Agregar juego",
        "Fondo de %s: %s  (Enter para cambiar)" % (THEMES[cfg["theme"]], "imagen personalizada" if cfg.get("bg", {}).get(str(cfg["theme"])) else "animado original"),
        "Salir del launcher"]
    vis = 9; top = max(0, min(sset - vis // 2, len(rows) - vis))
    for k in range(top, min(len(rows), top + vis)):
        rc = pygame.Rect(S(110), S(200) + (k - top) * S(76), W - S(220), S(66)); hits.append((rc, "srow", k))
        arect(rc, (0, 195, 227, 70) if k == sset else (255, 255, 255, 18), S(14))
        if k == sset: drect((0, 195, 227), rc, 2, border_radius=S(14))
        txt(rows[k], rc.x + S(24), rc.centery, 30, maxw=rc.w - S(48))
    txt("Enter/A: editar  ·  Supr/X: eliminar  ·  N: agregar  ·  T/Y: tema  ·  Esc/B/Tab: volver",
        W // 2, H - S(60), 24, (160, 185, 225), a="c")


def draw_form(t):
    screen.blit(grad((10, 16, 36), (26, 44, 92)), (0, 0))
    txt("Editar juego" if fedit is not None else "Nuevo juego", S(110), S(80), 52, b=True)
    rows = [(l, fdata.get(k, "")) for k, l, _ in FIELDS] + [("Buscar carátula", "buscando…" if cs["busy"] else ""), ("Guardar", ""), ("Cancelar", "")]
    rw = int(W * .55)
    for i, (l, v) in enumerate(rows):
        rc = pygame.Rect(S(110), S(170) + i * S(80), rw, S(70)); hits.append((rc, "frow", i))
        arect(rc, (0, 195, 227, 70) if i == fidx else (255, 255, 255, 18), S(14))
        if i == fidx: drect((0, 195, 227), rc, 2, border_radius=S(14))
        txt(l, rc.x + S(24), rc.centery, 26, b=True, maxw=S(330))
        if v: txt(v, rc.right - S(24), rc.centery, 22, (190, 215, 255), a="r", maxw=rc.w - S(400))
    draw_thumbs()
    txt("Enter/A: editar campo  ·  < > cambia plataforma  ·  Supr: vaciar  ·  Esc/B: volver", W // 2, H - S(50), 24, (160, 185, 225), a="c")


def ask(kind, title, init=""):
    r = tk.Tk(); r.withdraw(); r.attributes("-topmost", True); r.lift(); r.focus_force()
    try:
        if kind == "text": return simpledialog.askstring(title, title, initialvalue=init, parent=r)
        ft = {"exe": [("Ejecutable", "*.exe"), ("Todos", "*.*")], "rom": [("Todos", "*.*")],
              "img": [("Imágenes", "*.png *.jpg *.jpeg *.bmp *.webp"), ("Todos", "*.*")]}[kind]
        v = filedialog.askopenfilename(title=title, filetypes=ft, parent=r)
        return os.path.normpath(v) if v else None
    except Exception:
        return None
    finally:
        try: r.destroy()
        except Exception: pass
        pygame.event.clear()


def confirm(msg):
    r = tk.Tk(); r.withdraw(); r.attributes("-topmost", True)
    try: return messagebox.askyesno("Confirmar", msg, parent=r)
    finally: r.destroy(); pygame.event.clear()


# ---------------------------------------------------------------- lógica
def set_mode():
    global screen
    if full:
        try: sw, sh = ctypes.windll.user32.GetSystemMetrics(0), ctypes.windll.user32.GetSystemMetrics(1)
        except Exception: sw, sh = pygame.display.get_desktop_sizes()[0]
        os.environ["SDL_VIDEO_WINDOW_POS"] = "0,0"
        screen = pygame.display.set_mode((sw, sh), pygame.NOFRAME)
    else:
        screen = pygame.display.set_mode((1280, 720), pygame.RESIZABLE)


def toggle_full():
    global full
    full = not full; set_mode()


def clean_env():
    """Copia del entorno sin rastros de PyInstaller (evita conflictos de DLL como vcruntime140.dll)."""
    env = os.environ.copy()
    for k in list(env):
        if k.upper() in ("_MEIPASS2", "PYTHONHOME", "PYTHONPATH") or k.upper().startswith("_PYI"):
            env.pop(k, None)
    norm = lambda p: os.path.normcase(os.path.normpath(p))
    mei = norm(sys._MEIPASS) if getattr(sys, "_MEIPASS", None) else None

    def bad(p):
        if not p.strip(): return True
        n = norm(p)
        if mei and (n == mei or n.startswith(mei + os.sep)): return True
        return (os.sep + "temp" + os.sep + "_mei") in (n + os.sep)

    env["PATH"] = os.pathsep.join(p for p in env.get("PATH", "").split(os.pathsep) if not bad(p))
    return env


def launch(g):
    global proc
    emu, rom = g.get("emu", ""), g.get("rom", "")
    if not os.path.isfile(emu): return toast("No se encuentra el emulador: " + emu)
    pc = g.get("console") == "PC" and not rom
    if not pc and not os.path.exists(rom): return toast("No se encuentra la ROM/ISO: " + rom)
    mei = getattr(sys, "_MEIPASS", None)
    try:
        emu_abs = os.path.abspath(emu)
        emu_dir = os.path.dirname(emu_abs)
        if os.name == "nt":
            if mei:
                try: ctypes.windll.kernel32.SetDllDirectoryW(None)
                except Exception: pass
            for k in list(os.environ):
                if k.upper() in ("_MEIPASS2", "PYTHONHOME", "PYTHONPATH") or k.upper().startswith("_PYI"):
                    os.environ.pop(k, None)
            params = "" if pc else ('"%s"' % os.path.abspath(rom))
            res = ctypes.windll.shell32.ShellExecuteW(None, "open", emu_abs, params, emu_dir, 1)
            if res <= 32:
                cmd = ['cmd.exe', '/c', 'start', '""', '/D', emu_dir, emu_abs] + ([] if pc else [os.path.abspath(rom)])
                subprocess.Popen(cmd, cwd=emu_dir, env=clean_env(), creationflags=subprocess.CREATE_NO_WINDOW)
        else:
            proc = subprocess.Popen([emu_abs] if pc else [emu_abs, rom], cwd=emu_dir, env=clean_env())
        discord_rpc.set_activity("Emulador Universal", "Jugando: %s (%s)" % (g.get("name", "Juego"), g.get("console", "Consola")))
        toast("Iniciando %s..." % g.get("name", "juego"))
    except Exception as ex:
        proc = None; toast("Error al iniciar: %s" % ex)
    finally:
        if os.name == "nt" and mei:
            try: ctypes.windll.kernel32.SetDllDirectoryW(mei)
            except Exception: pass



def set_theme(i):
    global bar, cat, flt, cpos
    cfg["theme"] = i % 5; save(); bar = None; flt = None; cat = 1; cpos = 1.0


def open_settings():
    global mode, sset
    mode = "settings"; sset = min(sset, len(cfg["games"]) + 2)


def open_form(i):
    global mode, fdata, fidx, fedit
    fedit = i; fidx = 0; mode = "form"; cs.update(res=[], msg="", surf=[], sk=None)
    fdata = dict(cfg["games"][i]) if i is not None else {k: "" for k, _, _ in FIELDS}
    if not fdata.get("console"): fdata["console"] = "PS3"


def bar_do(n):
    global running
    if n == "settings": open_settings()
    elif n == "theme": set_theme(cfg["theme"] + 1)
    elif n == "dark": cfg["dark"] = not cfg["dark"]; save()
    elif n == "exit": start_exit()


def nav(a, n, cols):
    global sel
    d = {"L": -1, "R": 1, "U": -cols, "D": cols}[a]
    if 0 <= sel + d < n: sel += d


def home_act(a):
    global sel, bar, cat, ipos, flt, running
    G = games(); n = len(G); th = cfg["theme"]
    if a == "DEL": return gbar_do(1)
    if a == "ADD": return open_form(None)
    if a == "OK" and delmode and n and bar is None and (th != 1 or cat == 1): return del_game(G[xs[1] if th == 1 else sel])
    if a in ("SET", "X"): return open_settings()
    if a == "THEME": return set_theme(th + 1)
    if a == "DARK": return bar_do("dark")
    if a == "BACK": return set_menu(False) if menu_open else toggle_full()
    if a == "QUIT": start_exit(); return
    if th == 1:
        items = xmb_items(cat)
        if a in ("L", "R"):
            cat = max(0, min(2, cat + (1 if a == "R" else -1))); ipos = xs[cat]
        elif a == "U": xs[cat] = max(0, xs[cat] - 1)
        elif a == "D": xs[cat] = min(len(items) - 1, xs[cat] + 1)
        elif a == "OK" and items:
            pl = items[min(xs[cat], len(items) - 1)][2]
            if cat == 0: bar_do(pl)
            elif cat == 1: launch(pl)
            else: flt = pl; cat = 1; xs[1] = 0; ipos = 0
        return
    if th in BARS:
        bars = BARS[th]
        if bar is not None:
            if a == "L": bar = max(0, bar - 1)
            elif a == "R": bar = min(len(bars) - 1, bar + 1)
            elif a == "U": bar = None
            elif a == "OK": bar_do(bars[bar][1])
            return
        if th == 2:
            if a in ("L", "R"): nav(a, n, 1)
            elif a == "D": bar = 0
        else:
            if a in ("L", "R"): nav(a, n, 1)
            elif a == "U" and sel >= 4: sel -= 4
            elif a == "D":
                if (sel % 12) // 4 == 2 or sel + 4 >= n: bar = 0
                else: sel += 4
        if a == "OK" and n: launch(G[sel])
        return
    if a in ("L", "R"): nav(a, n, 1)
    elif a in ("U", "D") and th == 3: nav(a, n, 5)
    elif a == "OK" and n: launch(G[sel])


def set_act(a):
    global sset, mode
    n = len(cfg["games"])
    if a == "U": sset = max(0, sset - 1)
    elif a == "D": sset = min(n + 2, sset + 1)
    elif a == "L": set_theme(cfg["theme"] - 1)
    elif a in ("R", "THEME"): set_theme(cfg["theme"] + 1)
    elif a in ("BACK", "SET"): mode = "home"
    elif a == "ADD": open_form(None)
    elif a == "OK":
        if sset < n: open_form(sset)
        elif sset == n: open_form(None)
        elif sset == n + 1: toggle_bg()
        else: bar_do("exit")
    elif a in ("DEL", "X") and sset < n and confirm("¿Eliminar '%s'?" % cfg["games"][sset]["name"]):
        del cfg["games"][sset]; save(); _c.clear(); sset = max(0, min(sset, len(cfg["games"])))


def form_act(a):
    global fidx, mode, sset
    if a == "U": fidx = max(0, fidx - 1)
    elif a == "D": fidx = min(7, fidx + 1)
    elif a == "BACK": mode = "settings"
    elif a == "DEL" and fidx < 5 and fidx != 1: fdata[FIELDS[fidx][0]] = ""
    elif a in ("L", "R") and fidx == 1: cycle_plat(1 if a == "R" else -1)
    elif a == "OK":
        if fidx == 1: cycle_plat()
        elif fidx < 5:
            k, l, kind = FIELDS[fidx]; v = ask(kind, l, fdata.get(k, ""))
            if v is not None: fdata[k] = v
        elif fidx == 5: start_search(fdata.get("name", ""), fdata.get("console", ""))
        elif fidx == 6:
            if not fdata["name"].strip(): return toast("El nombre es obligatorio")
            if fedit is None: cfg["games"].append(dict(fdata)); sset = len(cfg["games"]) - 1
            else: cfg["games"][fedit] = dict(fdata)
            save(); _c.clear(); mode = "settings"
        else: mode = "settings"


def act(a):
    if len(a) == 2 and a[0] == "T" and a[1].isdigit(): return set_theme(int(a[1]) - 1)
    {"home": home_act, "settings": set_act, "form": form_act}[mode](a)


def mouse(e):
    global sel, bar, fidx, sset
    click = e.type == pygame.MOUSEBUTTONDOWN and e.button == 1
    if click and menu_open and not any(k in ("mrow", "menu", "avatar") and rc.collidepoint(e.pos) for rc, k, _ in hits): set_menu(False); return
    if click and rmenu_open and not any(k in ("rrow", "rmenu", "rbtn") and rc.collidepoint(e.pos) for rc, k, _ in hits): set_rmenu(False); return
    if click and rmenu_open and not any(k in ("rrow", "rmenu", "rbtn") and rc.collidepoint(e.pos) for rc, k, _ in hits): set_rmenu(False); return
    for rc, kind, i in reversed(hits):
        if not rc.collidepoint(e.pos): continue
        if kind == "game": sel, bar = i, None
        elif kind == "bar": bar = i
        elif kind == "frow": fidx = i
        elif kind == "srow": sset = i
        if click:
            if kind == "game": del_game(games()[i]) if delmode else launch(games()[i])
            elif kind == "bar": bar_do(BARS[cfg["theme"]][i][1])
            elif kind == "set": open_settings()
            elif kind == "frow": form_act("OK")
            elif kind == "srow": set_act("OK")
            elif kind == "thumb": pick_thumb(i)
            elif kind == "avatar":
                if menu_open: set_menu(False); pick_avatar()
                else: set_menu(True)
            elif kind == "mrow": menu_pick(i)
            elif kind == "media": media_key((0xB1, 0xB3, 0xB0)[i])
            elif kind == "gbar": gbar_do(i)
            elif kind == "rbtn": set_rmenu(not rmenu_open)
            elif kind == "rrow":
                set_rmenu(False)
                open_form(None) if i == 0 else open_settings()
            elif kind == "rbtn": set_rmenu(not rmenu_open)
            elif kind == "rrow":
                set_rmenu(False)
                open_form(None) if i == 0 else open_settings()
        return


KEYS = {pygame.K_LEFT: "L", pygame.K_RIGHT: "R", pygame.K_UP: "U", pygame.K_DOWN: "D", pygame.K_RETURN: "OK",
        pygame.K_KP_ENTER: "OK", pygame.K_ESCAPE: "BACK", pygame.K_TAB: "SET", pygame.K_c: "SET", pygame.K_t: "THEME",
        pygame.K_d: "DARK", pygame.K_DELETE: "DEL", pygame.K_n: "ADD", pygame.K_q: "QUIT",
        pygame.K_1: "T1", pygame.K_2: "T2", pygame.K_3: "T3", pygame.K_4: "T4", pygame.K_5: "T5"}
BTN = {0: "OK", 1: "BACK", 2: "X", 3: "THEME", 4: "DARK", 5: "DARK", 7: "SET"}


def main():
    global W, H, pos, cpos, ipos, sel, proc, running, INK, PILL, LIGHT
    try: ctypes.windll.user32.SetProcessDPIAware()
    except Exception: pass
    pygame.init(); pygame.display.set_caption("Emulador Universal"); pygame.key.set_repeat(350, 80)
    try: os.makedirs(COVERS, exist_ok=True)
    except Exception: pass
    set_mode(); threading.Thread(target=media_thread, daemon=True).start()
    clock = pygame.time.Clock(); joys = []; axes = {}
    while running:
        dt = clock.tick(10 if proc else 60) / 1000; t = time.time() - T0
        W, H = screen.get_size()
        for e in pygame.event.get():
            if e.type == pygame.QUIT: running = False
            elif proc or exit_t: continue
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_F11: toggle_full()
                elif e.key in KEYS: act(KEYS[e.key])
            elif e.type == pygame.JOYDEVICEADDED: joys.append(pygame.joystick.Joystick(e.device_index))
            elif e.type == pygame.JOYHATMOTION:
                x, y = e.value
                if x: act("R" if x > 0 else "L")
                elif y: act("U" if y > 0 else "D")
            elif e.type == pygame.JOYAXISMOTION and e.axis in (0, 1):
                v = 0 if abs(e.value) < .55 else (1 if e.value > 0 else -1)
                if axes.get((e.instance_id, e.axis), 0) != v:
                    axes[(e.instance_id, e.axis)] = v
                    if v: act(("L", "R")[v > 0] if e.axis == 0 else ("U", "D")[v > 0])
            elif e.type == pygame.JOYBUTTONDOWN and e.button in BTN: act(BTN[e.button])
            elif e.type == pygame.MOUSEWHEEL and e.y:
                up = e.y > 0
                act(("U" if up else "D") if (mode != "home" or cfg["theme"] in (1, 3, 4)) else ("L" if up else "R"))
            elif e.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN): mouse(e)
        if proc and proc.poll() is not None:
            proc = None; set_mode(); pygame.event.clear()
        G = games(); sel = max(0, min(sel, len(G) - 1)); xs[1] = max(0, min(xs[1], len(G) - 1))
        k = min(1, dt * 12); pos += (sel - pos) * k; cpos += (cat - cpos) * k; ipos += (xs[cat] - ipos) * k
        LIGHT = mode == "home" and is_light(); INK = (17, 17, 17) if LIGHT else WHITE
        PILL = (255, 255, 255, 205) if LIGHT else (30, 30, 36, 190)
        hits.clear()
        if mode == "home":
            TH_FN[cfg["theme"]](t, G); draw_player(t); draw_avatar(); draw_actionbar(t); draw_avatar_menu(); draw_right_drawer(); draw_right_drawer()
        elif mode == "settings": draw_settings(t)
        else: draw_form(t)
        if time.time() < toast_msg[1]:
            r = txt(toast_msg[0], W // 2, H - S(160), 28, PURE, a="c")
            arect(r.inflate(S(50), S(26)), (0, 0, 0, 200), S(20)); txt(toast_msg[0], W // 2, H - S(160), 28, PURE, a="c")
        if exit_t:
            p = min(1.0, (time.time() - exit_t) / .4); R = math.hypot(W, H) / 2 * (1 - p) ** 1.5
            ov = pygame.Surface((W // 4, H // 4), pygame.SRCALPHA); ov.fill((0, 0, 0, 255))
            pygame.draw.circle(ov, (0, 0, 0, 0), (W // 8, H // 8), int(R / 4))
            screen.blit(pygame.transform.smoothscale(ov, (W, H)), (0, 0))
            if p >= 1: running = False
        pygame.display.flip()
    pygame.quit()


if __name__ == "__main__":
    main()
