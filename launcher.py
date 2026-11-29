# -*- coding: utf-8 -*-
"""Emu Launcher: lanzador de emuladores con 5 temas (PS4, PS3, Switch, Vita, Wii).
Dependencia: pygame. tkinter (incluido en Python) se usa solo para los diálogos de archivos."""
import json, os, sys, math, time, random, zlib, subprocess, datetime, ctypes
import tkinter as tk
from tkinter import filedialog, simpledialog, messagebox
import pygame

BASE = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
CFG_PATH = os.path.join(BASE, "config.json")
THEMES = ["PlayStation 4", "PlayStation 3", "Nintendo Switch", "PS Vita", "Nintendo Wii"]
BARS = {2: [("Ajustes", "settings", "gear"), ("Tema", "theme", "theme"), ("Claro/Oscuro", "dark", "sun"), ("Salir", "exit", "power")],
        4: [("Ajustes", "settings", "gear"), ("Salir", "exit", "power")]}
FIELDS = [("name", "Nombre del juego", "text"), ("console", "Consola", "text"),
          ("emu", "Emulador (.exe)", "exe"), ("rom", "ROM / ISO", "rom"), ("cover", "Portada (.png/.jpg)", "img")]
DIAS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
WHITE = (255, 255, 255)


def load_cfg():
    try:
        with open(CFG_PATH, encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        d = {}
    d.setdefault("theme", 0); d.setdefault("dark", False); d.setdefault("games", [])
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
hits = []; toast_msg = ("", 0); T0 = time.time()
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
    if maxw:
        while sz > 14 and font(S(sz), b, fn).size(s)[0] > maxw: sz -= 2
        if font(S(sz), b, fn).size(s)[0] > maxw:
            while len(s) > 3 and font(S(sz), b, fn).size(s + "…")[0] > maxw: s = s[:-1]
            s += "…"
    f = font(S(sz), b, fn)
    img = f.render(s, True, col)
    r = img.get_rect()
    setattr(r, {"l": "midleft", "c": "center", "r": "midright"}[a], (int(x), int(y)))
    if sh: screen.blit(f.render(s, True, (0, 0, 0)), r.move(S(2), S(2)))
    screen.blit(img, r)
    return r


def arect(rc, col, r=0, w=0):
    rc = pygame.Rect(rc)
    s = pygame.Surface(rc.size, pygame.SRCALPHA)
    pygame.draw.rect(s, col, s.get_rect(), w, border_radius=r)
    screen.blit(s, rc.topleft)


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
        m = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(m, (255, 255, 255, 255), m.get_rect(), border_radius=r)
        out.blit(m, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    _c[k] = out
    return out


_bt = [0, None]
def batt():
    if time.time() - _bt[0] > 20:
        _bt[0] = time.time()
        try:
            class P(ctypes.Structure):
                _fields_ = [("ac", ctypes.c_ubyte), ("fl", ctypes.c_ubyte), ("pct", ctypes.c_ubyte),
                            ("r", ctypes.c_ubyte), ("l", ctypes.c_ulong), ("f", ctypes.c_ulong)]
            p = P(); ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(p))
            _bt[1] = None if p.pct == 255 else p.pct
        except Exception:
            _bt[1] = None
    return _bt[1]


def status(xr, y, col, sz=30):
    b = batt(); w, h = S(40), S(20)
    r = pygame.Rect(xr - w, y - h // 2, w, h)
    pygame.draw.rect(screen, col, r, 2, border_radius=3)
    pygame.draw.rect(screen, col, (r.right, y - h // 5, S(4), h * 2 // 5))
    pygame.draw.rect(screen, col, (r.x + 3, r.y + 3, int((w - 6) * (100 if b is None else b) / 100), h - 6))
    txt(datetime.datetime.now().strftime("%H:%M"), r.x - S(16), y, sz, col, a="r")


def glyph(k, cx, cy, r, col):
    cx, cy, r = int(cx), int(cy), int(r); w = max(2, int(r * .18)); d = screen
    if k == "gear":
        for i in range(8):
            a = i * math.pi / 4
            pygame.draw.line(d, col, (cx + math.cos(a) * r * .6, cy + math.sin(a) * r * .6),
                             (cx + math.cos(a) * r, cy + math.sin(a) * r), max(2, int(r * .3)))
        pygame.draw.circle(d, col, (cx, cy), int(r * .7), w)
    elif k == "pad":
        pygame.draw.rect(d, col, (cx - r, cy - int(r * .55), r * 2, int(r * 1.1)), w, border_radius=int(r * .5))
        pygame.draw.line(d, col, (cx - r * .6, cy), (cx - r * .2, cy), w)
        pygame.draw.line(d, col, (cx - r * .4, cy - r * .2), (cx - r * .4, cy + r * .2), w)
        pygame.draw.circle(d, col, (cx + int(r * .35), cy), max(2, int(r * .1)))
        pygame.draw.circle(d, col, (cx + int(r * .6), cy - int(r * .12)), max(2, int(r * .1)))
    elif k == "tv":
        pygame.draw.rect(d, col, (cx - r, cy - int(r * .7), r * 2, int(r * 1.3)), w, border_radius=int(r * .15))
        pygame.draw.line(d, col, (cx - r * .5, cy + r * .9), (cx + r * .5, cy + r * .9), w)
    elif k == "theme":
        pygame.draw.circle(d, col, (cx, cy), r, w); pygame.draw.circle(d, col, (cx, cy), int(r * .5))
    elif k == "sun":
        pygame.draw.circle(d, col, (cx, cy), int(r * .45))
        for i in range(8):
            a = i * math.pi / 4
            pygame.draw.line(d, col, (cx + math.cos(a) * r * .7, cy + math.sin(a) * r * .7),
                             (cx + math.cos(a) * r, cy + math.sin(a) * r), w)
    elif k == "power":
        pygame.draw.arc(d, col, (cx - r, cy - r, r * 2, r * 2), math.radians(120), math.radians(420), w)
        pygame.draw.line(d, col, (cx, cy - r), (cx, cy), w)


def legend(items, fg):
    x = W - S(60)
    for letter, label in reversed(items):
        r = txt(label, x, H - S(50), 24, fg, a="r"); x = r.x - S(18)
        pygame.draw.circle(screen, fg, (x - S(14), H - S(50)), S(15), 2)
        txt(letter, x - S(14), H - S(50), 20, fg, True, "c"); x -= S(60)


# ---------------------------------------------------------------- temas
def th_ps4(t, G):
    screen.blit(grad((0, 55, 145), (0, 112, 209)), (0, 0)); waves(t)
    status(W - S(150), S(58), WHITE)
    rc = pygame.Rect(W - S(120), S(38), S(56), S(40))
    pygame.draw.rect(screen, WHITE, (rc.x, rc.y + S(10), rc.w, rc.h - S(10)), 3, border_radius=S(6))
    pygame.draw.rect(screen, WHITE, (rc.x + S(16), rc.y, S(24), S(14)), 3, border_radius=4)
    pygame.draw.line(screen, WHITE, (rc.x, rc.centery + S(4)), (rc.right, rc.centery + S(4)), 2)
    hits.append((rc, "set", 0))
    if not G:
        txt("No hay juegos. Pulsa Tab o C para añadir.", W // 2, H // 2, 40, a="c"); return
    big, sm, gap, x0 = S(430), S(210), S(26), S(120); yb = S(250) + big
    g = G[sel]; bx, by = x0, yb - big
    screen.blit(cover(g, big, big), (bx, by))
    w = S(4) + int(S(3) * (1 + math.sin(t * 4)) / 2)
    pygame.draw.rect(screen, WHITE, (bx - w, by - w, big + 2 * w, big + 2 * w), w)
    hits.append((pygame.Rect(bx, by, big, big), "game", sel))
    tx = bx + big + S(50)
    txt(g["name"], tx, by + S(50), 48, WHITE, True, maxw=S(390), sh=True)
    txt(g.get("console", ""), tx, by + S(110), 28, (190, 215, 255))
    btn = pygame.Rect(tx, by + big - S(64), S(250), S(60))
    arect(btn, (255, 255, 255, 50), S(30)); pygame.draw.rect(screen, WHITE, btn, 2, border_radius=S(30))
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
    screen.blit(grad((6, 14, 44), (10, 70, 140)), (0, 0)); ov = overlay()
    for k in range(4):
        up, dn = [], []
        for x in range(0, W + 40, 40):
            y = H * .58 + math.sin(x / S(320) + t * .45 + k * .9) * S(95) + math.sin(x / S(150) - t * .7 + k) * S(22) + k * S(14)
            up.append((x, y)); dn.append((x, y + S(46) + k * S(6)))
        pygame.draw.polygon(ov, (255, 255, 255, 16 + k * 4), up + dn[::-1])
    for p in parts:
        x = (p[0] * W + t * p[2] * 30) % W; y = (p[1] * H - t * p[2] * 12) % H
        pygame.draw.circle(ov, (255, 255, 255, int(40 + 40 * math.sin(t + p[0] * 9))), (int(x), int(y)), max(1, int(p[2] * S(2.5))))
    screen.blit(ov, (0, 0)); status(W - S(60), S(60), WHITE)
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
        if near > .9: pygame.draw.rect(screen, WHITE, (ix - size // 2, y - size // 2, size, size), 2, border_radius=S(10))
        tx = ix + size // 2 + S(26)
        txt(ti, tx, y - S(10) * near, 26 + int(22 * near), (int(120 + 135 * near),) * 3, near > .5, maxw=W - tx - S(40))
        if near > .5: txt(sub, tx, y + S(32), 22, (170, 200, 235), maxw=W - tx - S(40))


def th_switch(t, G):
    dark = cfg["dark"]; bg = (45, 45, 45) if dark else (235, 235, 235); fg = (235, 235, 235) if dark else (45, 45, 45)
    screen.fill(bg)
    pygame.draw.circle(screen, (230, 70, 70), (S(90), S(70)), S(34)); txt("P", S(90), S(70), 34, WHITE, True, "c")
    status(W - S(80), S(70), fg)
    sz, gap, y = S(320), S(44), int(H * .30)
    if not G: txt("No hay juegos. Pulsa Tab o C para añadir.", W // 2, H // 2, 38, fg, a="c")
    for i, g in enumerate(G):
        x = int(W / 2 - sz / 2 + (i - pos) * (sz + gap))
        if x > W or x + sz < 0: continue
        rc = pygame.Rect(x, y, sz, sz); screen.blit(cover(g, sz, sz, S(8)), rc.topleft); hits.append((rc, "game", i))
        if i == sel and bar is None:
            w = S(6) + int(S(3) * math.sin(t * 5))
            arect(rc.inflate(S(36), S(36)), (0, 195, 227, 50), S(18))
            pygame.draw.rect(screen, (0, 195, 227), rc.inflate(S(16), S(16)), w, border_radius=S(12))
            txt(g["name"], x, y - S(38), 34, fg, True, maxw=sz + gap)
    bars = BARS[2]
    for j, (lab, _, gl) in enumerate(bars):
        cx, cy = int(W / 2 + (j - 1.5) * S(130)), H - S(130)
        pygame.draw.circle(screen, (255, 255, 255) if not dark else (75, 75, 75), (cx, cy), S(40))
        glyph(gl, cx, cy, S(18), fg); hits.append((pygame.Rect(cx - S(40), cy - S(40), S(80), S(80)), "bar", j))
        if bar == j:
            pygame.draw.circle(screen, (0, 195, 227), (cx, cy), S(46), S(5)); txt(lab, cx, cy + S(66), 22, fg, a="c")
    legend([("A", "Iniciar"), ("X", "Ajustes")], fg)


def th_vita(t, G):
    screen.blit(grad((0, 100, 220), (70, 215, 240)), (0, 0)); waves(t, 4, 60, 30, .6)
    pygame.draw.rect(screen, (0, 0, 0), (0, 0, W, S(40))); status(W - S(30), S(20), WHITE, 22)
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
        pygame.draw.circle(screen, WHITE, (cx, cy), dd // 2, 4 if on else 2)
        if on: pygame.draw.circle(screen, (255, 255, 255), (cx, cy), dd // 2 + S(6) + int(S(4) * math.sin(t * 5)), 2)
        txt(G[i]["name"], cx, cy + dd // 2 + S(26), 24, WHITE, a="c", sh=True, maxw=cw - S(20))
        hits.append((pygame.Rect(cx - dd // 2, cy - dd // 2, dd, dd), "game", i))
    btn = pygame.Rect(W // 2 - S(150), H - S(120), S(300), S(70))
    arect(btn, (255, 255, 255, 215), S(35)); pygame.draw.rect(screen, WHITE, btn, 3, border_radius=S(35))
    txt("Iniciar", btn.centerx, btn.centery, 32, (0, 110, 200), True, "c"); hits.append((btn, "game", sel))
    if len(G) > 15: txt("Página %d/%d" % (page + 1, (len(G) - 1) // 15 + 1), S(60), H - S(60), 24)


_wb = {}
def th_wii(t, G):
    if (W, H) not in _wb:
        s = pygame.Surface((W, H)); s.fill((250, 250, 250))
        for y in range(0, H, S(7)): pygame.draw.line(s, (240, 240, 242), (0, y), (W, y), max(1, S(2)))
        _wb[(W, H)] = s
    screen.blit(_wb[(W, H)], (0, 0))
    cw, ch, gp = S(340), S(190), S(36); gx = (W - (4 * cw + 3 * gp)) // 2; gy = S(60); page = sel // 12; blue = (52, 190, 237)
    for k in range(12):
        i = page * 12 + k; r, c = divmod(k, 4); rc = pygame.Rect(gx + c * (cw + gp), gy + r * (ch + gp), cw, ch)
        if i < len(G):
            screen.blit(cover(G[i], cw, ch, S(30)), rc.topleft); hits.append((rc, "game", i))
            if i == sel and bar is None: pygame.draw.rect(screen, blue, rc.inflate(S(14), S(14)), S(7), border_radius=S(36))
            else: arect(rc, (0, 0, 0, 40), S(30), 2)
        else:
            arect(rc, (190, 195, 200, 90), S(30)); txt("Wii", rc.centerx, rc.centery, 44, (205, 208, 214), True, "c")
    if G and bar is None:
        ib = pygame.Rect(gx, gy + 3 * ch + 2 * gp + S(24), 4 * cw + 3 * gp, S(80))
        arect(ib, (255, 255, 255, 235), S(40)); pygame.draw.rect(screen, blue, ib, 3, border_radius=S(40))
        txt(G[sel]["name"], ib.x + S(36), ib.centery, 34, (70, 80, 95), True, maxw=ib.w - S(360))
        bt = pygame.Rect(ib.right - S(270), ib.y + S(10), S(250), S(60))
        pygame.draw.rect(screen, blue, bt, border_radius=S(30)); txt("Comenzar", bt.centerx, bt.centery, 30, WHITE, True, "c")
        hits.append((ib, "game", sel))
    pygame.draw.ellipse(screen, (200, 205, 212), (-int(W * .12), H - S(158), int(W * 1.24), S(700)))
    pygame.draw.ellipse(screen, (226, 230, 234), (-int(W * .12), H - S(150), int(W * 1.24), S(700)))
    for j, (lab, _, gl) in enumerate(BARS[4]):
        cx, cy = (S(170) if j == 0 else W - S(170)), H - S(80)
        pygame.draw.circle(screen, WHITE, (cx, cy), S(62)); pygame.draw.circle(screen, (185, 190, 198), (cx, cy), S(62), 4)
        glyph(gl, cx, cy - S(12), S(20), (52, 150, 200)); txt(lab, cx, cy + S(32), 20, (90, 100, 115), a="c")
        if bar == j: pygame.draw.circle(screen, blue, (cx, cy), S(66), S(6))
        hits.append((pygame.Rect(cx - S(62), cy - S(62), S(124), S(124)), "bar", j))
    n = datetime.datetime.now()
    txt(n.strftime("%H:%M"), W // 2, H - S(95), 64, (90, 98, 110), True, "c", fn="consolas,couriernew")
    txt("%s %d/%d" % (DIAS[n.weekday()], n.day, n.month), W // 2, H - S(40), 26, (110, 118, 130), a="c", fn="consolas,couriernew")
    if len(G) > 12: txt("%d/%d" % (page + 1, (len(G) - 1) // 12 + 1), W - S(60), gy + S(10), 22, (130, 138, 150), a="r")


TH_FN = [th_ps4, th_ps3, th_switch, th_vita, th_wii]


# ---------------------------------------------------------------- ajustes y formulario
def draw_settings(t):
    screen.blit(grad((10, 16, 36), (26, 44, 92)), (0, 0))
    txt("Configuración", S(110), S(80), 52, b=True)
    txt("Tema: %s    (<  >  /  T  /  1-5)" % THEMES[cfg["theme"]], S(110), S(140), 26, (150, 190, 240))
    rows = ["%s   ·   %s" % (g["name"], g.get("console", "")) for g in cfg["games"]] + ["+  Agregar juego", "Salir del launcher"]
    vis = 9; top = max(0, min(sset - vis // 2, len(rows) - vis))
    for k in range(top, min(len(rows), top + vis)):
        rc = pygame.Rect(S(110), S(200) + (k - top) * S(76), W - S(220), S(66))
        arect(rc, (0, 195, 227, 70) if k == sset else (255, 255, 255, 18), S(14))
        if k == sset: pygame.draw.rect(screen, (0, 195, 227), rc, 2, border_radius=S(14))
        txt(rows[k], rc.x + S(24), rc.centery, 30, maxw=rc.w - S(48))
    txt("Enter/A: editar  ·  Supr/X: eliminar  ·  N: agregar  ·  T/Y: tema  ·  Esc/B/Tab: volver",
        W // 2, H - S(60), 24, (160, 185, 225), a="c")


def draw_form(t):
    screen.blit(grad((10, 16, 36), (26, 44, 92)), (0, 0))
    txt("Editar juego" if fedit is not None else "Nuevo juego", S(110), S(80), 52, b=True)
    rows = [(l, fdata.get(k, "")) for k, l, _ in FIELDS] + [("Guardar", ""), ("Cancelar", "")]
    for i, (l, v) in enumerate(rows):
        rc = pygame.Rect(S(110), S(180) + i * S(88), W - S(220), S(76))
        arect(rc, (0, 195, 227, 70) if i == fidx else (255, 255, 255, 18), S(14))
        if i == fidx: pygame.draw.rect(screen, (0, 195, 227), rc, 2, border_radius=S(14))
        txt(l, rc.x + S(24), rc.centery, 28, b=True)
        if v: txt(v, rc.right - S(24), rc.centery, 24, (190, 215, 255), a="r", maxw=rc.w - S(480))
    txt("Enter/A: editar campo  ·  Supr: vaciar  ·  Esc/B: cancelar", W // 2, H - S(50), 24, (160, 185, 225), a="c")


def ask(kind, title, init=""):
    r = tk.Tk(); r.withdraw(); r.attributes("-topmost", True); r.lift(); r.focus_force()
    try:
        if kind == "text": return simpledialog.askstring(title, title, initialvalue=init, parent=r)
        ft = {"exe": [("Ejecutable", "*.exe"), ("Todos", "*.*")], "rom": [("Todos", "*.*")],
              "img": [("Imágenes", "*.png *.jpg *.jpeg *.bmp *.webp"), ("Todos", "*.*")]}[kind]
        v = filedialog.askopenfilename(title=title, filetypes=ft, parent=r)
        return os.path.normpath(v) if v else None
    finally:
        r.destroy(); pygame.event.clear()


def confirm(msg):
    r = tk.Tk(); r.withdraw(); r.attributes("-topmost", True)
    try: return messagebox.askyesno("Confirmar", msg, parent=r)
    finally: r.destroy(); pygame.event.clear()


# ---------------------------------------------------------------- lógica
def set_mode():
    global screen
    screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN) if full else pygame.display.set_mode((1280, 720), pygame.RESIZABLE)


def toggle_full():
    global full
    full = not full; set_mode()


def launch(g):
    global proc
    emu, rom = g.get("emu", ""), g.get("rom", "")
    if not os.path.isfile(emu): return toast("No se encuentra el emulador: " + emu)
    if not os.path.isfile(rom): return toast("No se encuentra la ROM/ISO: " + rom)
    try:
        proc = subprocess.Popen([emu, rom], cwd=os.path.dirname(emu) or None)
        pygame.display.iconify()
    except Exception as ex:
        proc = None; toast("Error al iniciar: %s" % ex)


def set_theme(i):
    global bar, cat, flt, cpos
    cfg["theme"] = i % 5; save(); bar = None; flt = None; cat = 1; cpos = 1.0


def open_settings():
    global mode, sset
    mode = "settings"; sset = min(sset, len(cfg["games"]) + 1)


def open_form(i):
    global mode, fdata, fidx, fedit
    fedit = i; fidx = 0; mode = "form"
    fdata = dict(cfg["games"][i]) if i is not None else {k: "" for k, _, _ in FIELDS}


def bar_do(n):
    global running
    if n == "settings": open_settings()
    elif n == "theme": set_theme(cfg["theme"] + 1)
    elif n == "dark": cfg["dark"] = not cfg["dark"]; save()
    elif n == "exit": running = False


def nav(a, n, cols):
    global sel
    d = {"L": -1, "R": 1, "U": -cols, "D": cols}[a]
    if 0 <= sel + d < n: sel += d


def home_act(a):
    global sel, bar, cat, ipos, flt, running
    G = games(); n = len(G); th = cfg["theme"]
    if a in ("SET", "X"): return open_settings()
    if a == "THEME": return set_theme(th + 1)
    if a == "DARK": return bar_do("dark")
    if a == "BACK": return toggle_full()
    if a == "QUIT": running = False; return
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
    elif a == "D": sset = min(n + 1, sset + 1)
    elif a == "L": set_theme(cfg["theme"] - 1)
    elif a in ("R", "THEME"): set_theme(cfg["theme"] + 1)
    elif a in ("BACK", "SET"): mode = "home"
    elif a == "ADD": open_form(None)
    elif a == "OK":
        if sset < n: open_form(sset)
        elif sset == n: open_form(None)
        else: bar_do("exit")
    elif a in ("DEL", "X") and sset < n and confirm("¿Eliminar '%s'?" % cfg["games"][sset]["name"]):
        del cfg["games"][sset]; save(); _c.clear(); sset = max(0, min(sset, len(cfg["games"])))


def form_act(a):
    global fidx, mode, sset
    if a == "U": fidx = max(0, fidx - 1)
    elif a == "D": fidx = min(6, fidx + 1)
    elif a == "BACK": mode = "settings"
    elif a == "DEL" and fidx < 5: fdata[FIELDS[fidx][0]] = ""
    elif a == "OK":
        if fidx < 5:
            k, l, kind = FIELDS[fidx]; v = ask(kind, l, fdata.get(k, ""))
            if v is not None: fdata[k] = v
        elif fidx == 5:
            if not fdata["name"].strip(): return toast("El nombre es obligatorio")
            if fedit is None: cfg["games"].append(dict(fdata)); sset = len(cfg["games"]) - 1
            else: cfg["games"][fedit] = dict(fdata)
            save(); _c.clear(); mode = "settings"
        else: mode = "settings"


def act(a):
    if len(a) == 2 and a[0] == "T" and a[1].isdigit(): return set_theme(int(a[1]) - 1)
    {"home": home_act, "settings": set_act, "form": form_act}[mode](a)


def mouse(e):
    global sel, bar
    if mode != "home": return
    for rc, kind, i in reversed(hits):
        if rc.collidepoint(e.pos):
            if kind == "game": sel, bar = i, None
            elif kind == "bar": bar = i
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                if kind == "game": launch(games()[i])
                elif kind == "bar": bar_do(BARS[cfg["theme"]][i][1])
                else: open_settings()
            return


KEYS = {pygame.K_LEFT: "L", pygame.K_RIGHT: "R", pygame.K_UP: "U", pygame.K_DOWN: "D", pygame.K_RETURN: "OK",
        pygame.K_KP_ENTER: "OK", pygame.K_ESCAPE: "BACK", pygame.K_TAB: "SET", pygame.K_c: "SET", pygame.K_t: "THEME",
        pygame.K_d: "DARK", pygame.K_DELETE: "DEL", pygame.K_n: "ADD", pygame.K_q: "QUIT",
        pygame.K_1: "T1", pygame.K_2: "T2", pygame.K_3: "T3", pygame.K_4: "T4", pygame.K_5: "T5"}
BTN = {0: "OK", 1: "BACK", 2: "X", 3: "THEME", 4: "DARK", 5: "DARK", 7: "SET"}


def main():
    global W, H, pos, cpos, ipos, sel, proc, running
    pygame.init(); pygame.display.set_caption("Emu Launcher"); pygame.key.set_repeat(350, 80)
    set_mode(); clock = pygame.time.Clock(); joys = []; axes = {}
    while running:
        dt = clock.tick(10 if proc else 60) / 1000; t = time.time() - T0
        W, H = screen.get_size()
        for e in pygame.event.get():
            if e.type == pygame.QUIT: running = False
            elif proc: continue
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
            elif e.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN): mouse(e)
        if proc and proc.poll() is not None:
            proc = None; set_mode(); pygame.event.clear()
        G = games(); sel = max(0, min(sel, len(G) - 1)); xs[1] = max(0, min(xs[1], len(G) - 1))
        k = min(1, dt * 12); pos += (sel - pos) * k; cpos += (cat - cpos) * k; ipos += (xs[cat] - ipos) * k
        hits.clear()
        if mode == "home": TH_FN[cfg["theme"]](t, G)
        elif mode == "settings": draw_settings(t)
        else: draw_form(t)
        if time.time() < toast_msg[1]:
            r = txt(toast_msg[0], W // 2, H - S(160), 28, WHITE, a="c")
            arect(r.inflate(S(50), S(26)), (0, 0, 0, 200), S(20)); txt(toast_msg[0], W // 2, H - S(160), 28, WHITE, a="c")
        pygame.display.flip()
    pygame.quit()


if __name__ == "__main__":
    main()
