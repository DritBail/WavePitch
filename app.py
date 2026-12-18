import json
import math
import queue
import sys
import threading
import time
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox

import numpy as np
import pretty_midi

import i18n
import motor
import sintetizador
from i18n import t


def carpeta_base():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent


BASE = carpeta_base()
AJUSTES_JSON = BASE / "ajustes.json"
CARPETA_GRAB = BASE / "Grabaciones"
CARPETA_SALIDA = BASE / "Canciones"

VENTANA = "#1d1d1d"
BARRA = "#181818"
AREA = "#303030"
CABECERA = "#3a3a3a"
PANEL_TIT = "#3d3d3d"
PANEL_CUERPO = "#333333"
WIDGET = "#545454"
WIDGET_H = "#656565"
WIDGET_OFF = "#3b3b3b"
CAMPO = "#1d1d1d"
AZUL = "#4772b3"
AZUL_H = "#5680c2"
ROJO = "#a63b3b"
ROJO_H = "#c24848"
NARANJA = "#ffa028"
TEXTO = "#e6e6e6"
TENUE = "#9a9a9a"
APAGADO = "#6a6a6a"
TEAL = "#6fcf97"

ROLLO_BG = "#262626"
FILA_B, FILA_N = "#313131", "#292929"
FILA_ESC_B, FILA_ESC_N = "#363c47", "#2d323b"
FILA_RAIZ = "#3d4a63"
REJ_16, REJ_BEAT, REJ_BAR = "#2c2c2c", "#3a3a3a", "#555555"
TECLA_B, TECLA_N = "#4a4a4a", "#222222"
NOTA, NOTA_BORDE = "#5b8dd6", "#2a456f"
NOTA_SEL, NOTA_SEL_BORDE = NARANJA, "#fff2d6"

if sys.platform.startswith("win"):
    FAM = "Segoe UI"
elif sys.platform == "darwin":
    FAM = "Helvetica Neue"
else:
    FAM = "DejaVu Sans"
FUENTE = (FAM, 9)
FUENTE_B = (FAM, 9, "bold")

INSTR_CODIGOS = ["suave", "piano", "sintetizador", "cuerdas", "guitarra"]
TIPOS_CODIGOS = ["melodia", "percusion"]
REJILLAS = {"1/4": 1, "1/8": 2, "1/16": 4}

DEFECTO = {"bpm": 100, "duracion": 30, "solo_conteo": False, "tipo": "melodia",
           "instrumento": "suave", "octava": "0", "ajustar": True,
           "sensibilidad": 60, "mic": "", "rejilla": "1/16", "idioma": i18n.IDIOMA_BASE,
           "bp_onset": 60, "bp_frame": 40, "bp_fmin": 80, "bp_fmax": 1100, "bp_minlen": 120}
FREQ_MIN_LIBRE = 30
FREQ_MAX_LIBRE = 3000


def _migrar(cfg):
    viejo = {"Melodía": "melodia", "Percusión": "percusion", "Flauta suave": "suave",
             "Piano": "piano", "Sintetizador": "sintetizador", "Cuerdas": "cuerdas",
             "Guitarra": "guitarra", "Predeterminado": ""}
    for k in ("tipo", "instrumento", "mic"):
        cfg[k] = viejo.get(cfg.get(k), cfg.get(k))
    if cfg["tipo"] not in TIPOS_CODIGOS:
        cfg["tipo"] = DEFECTO["tipo"]
    if cfg["instrumento"] not in INSTR_CODIGOS:
        cfg["instrumento"] = DEFECTO["instrumento"]
    return cfg


def cargar_ajustes():
    try:
        datos = json.loads(AJUSTES_JSON.read_text(encoding="utf-8"))
    except Exception:
        datos = {}
    return _migrar({**DEFECTO, **datos})


def cargar_acerca():
    por_defecto = {"version": "1.0", "autora": "[Tu nombre]", "redes": "[@tu_usuario]",
                   "github": "[tu-usuario]", "discord": "[tu-usuario]"}
    ruta = i18n.buscar("acerca_de.json")
    if ruta is not None:
        try:
            por_defecto.update(json.loads(ruta.read_text(encoding="utf-8")))
        except Exception:
            pass
    return por_defecto


def guardar_ajustes(d):
    try:
        AJUSTES_JSON.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def rrect(c, x0, y0, x1, y1, r=4, **kw):
    """Rectángulo redondeado dibujado con un polígono suavizado."""
    pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1, x1 - r, y1,
           x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
    return c.create_polygon(pts, smooth=True, **kw)


class _Base(tk.Canvas):
    def __init__(self, padre, alto, bg, ancho=None):
        super().__init__(padre, height=alto, bg=bg, highlightthickness=0, bd=0)
        if ancho:
            self.configure(width=ancho)
        self.bind("<Configure>", lambda e: self.pintar())

    def pintar(self):
        pass


class Popup:
    top = None
    anclaje = None
    t_abierto = 0.0

    @classmethod
    def abrir(cls, anclaje, items, ancho=0, x=None, y=None):
        cls.cerrar()
        top = tk.Toplevel(anclaje)
        top.overrideredirect(True)
        top.configure(bg="#0f0f0f")
        try:
            top.attributes("-topmost", True)
        except Exception:
            pass
        borde = tk.Frame(top, bg="#0f0f0f", padx=1, pady=1)
        borde.pack(fill="both", expand=True)
        cuerpo = tk.Frame(borde, bg=WIDGET_OFF, padx=3, pady=4)
        cuerpo.pack(fill="both", expand=True)
        for it in items:
            if it is None:
                tk.Frame(cuerpo, bg="#4a4a4a", height=1).pack(fill="x", padx=4, pady=4)
                continue
            texto, atajo, accion = it
            fila = tk.Frame(cuerpo, bg=WIDGET_OFF)
            fila.pack(fill="x")
            l1 = tk.Label(fila, text=texto, anchor="w", bg=WIDGET_OFF, fg=TEXTO, font=FUENTE,
                          padx=10, pady=3)
            l1.pack(side="left", fill="x", expand=True)
            l2 = tk.Label(fila, text=atajo, anchor="e", bg=WIDGET_OFF, fg=TENUE, font=FUENTE,
                          padx=10)
            l2.pack(side="right")
            for w in (fila, l1, l2):
                w.bind("<Enter>", lambda e, a=(fila, l1, l2): [
                    x_.configure(bg=AZUL) for x_ in a])
                w.bind("<Leave>", lambda e, a=(fila, l1, l2): [
                    x_.configure(bg=WIDGET_OFF) for x_ in a])
                w.bind("<ButtonRelease-1>", lambda e, f=accion: cls._elegir(f))
        top.update_idletasks()
        if x is None:
            x = anclaje.winfo_rootx()
        if y is None:
            y = anclaje.winfo_rooty() + anclaje.winfo_height() + 2
        ancho = max(ancho, top.winfo_reqwidth())
        if y + top.winfo_reqheight() > top.winfo_screenheight():
            y = max(0, anclaje.winfo_rooty() - top.winfo_reqheight() - 2)
        top.geometry(f"{ancho}x{top.winfo_reqheight()}+{x}+{y}")
        cls.top, cls.anclaje, cls.t_abierto = top, anclaje, time.monotonic()

    @classmethod
    def _elegir(cls, accion):
        cls.cerrar()
        accion()

    @classmethod
    def cerrar(cls):
        if cls.top is not None:
            try:
                cls.top.destroy()
            except Exception:
                pass
        cls.top = cls.anclaje = None

    @classmethod
    def fuera(cls, e):
        """Cierra el menú si se hace clic fuera de él."""
        if cls.top is None or time.monotonic() - cls.t_abierto < 0.1:
            return
        if str(e.widget).startswith(str(cls.top)):
            return
        cls.cerrar()


class Boton(_Base):
    def __init__(self, padre, texto, comando, bg=PANEL_CUERPO, color=WIDGET, hover=WIDGET_H,
                 fg=TEXTO, alto=24, ancho=None, fuente=FUENTE):
        super().__init__(padre, alto, bg, ancho)
        self.texto, self.cmd, self.color, self.hover, self.fg = texto, comando, color, hover, fg
        self.fuente, self.ok, self.sobre, self.pulsado = fuente, True, False, False
        self.bind("<Enter>", lambda e: self._set(sobre=True))
        self.bind("<Leave>", lambda e: self._set(sobre=False, pulsado=False))
        self.bind("<ButtonPress-1>", lambda e: self._set(pulsado=True))
        self.bind("<ButtonRelease-1>", self._soltar)

    def _set(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)
        self.pintar()

    def _soltar(self, e):
        activo = self.pulsado
        self._set(pulsado=False)
        if activo and self.ok and 0 <= e.x <= self.winfo_width() and 0 <= e.y <= self.winfo_height():
            self.cmd()

    def poner_texto(self, t):
        self.texto = t
        self.pintar()

    def habilitar(self, ok):
        if ok != self.ok:
            self.ok = ok
            self.pintar()

    def pintar(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 6:
            return
        if not self.ok:
            col, fg = WIDGET_OFF, APAGADO
        elif self.pulsado:
            col, fg = AZUL, "#ffffff"
        elif self.sobre:
            col, fg = self.hover, self.fg
        else:
            col, fg = self.color, self.fg
        rrect(self, 1, 1, w - 1, h - 1, 4, fill=col, outline="")
        self.create_text(w / 2, h / 2, text=self.texto, fill=fg, font=self.fuente)


class Deslizador(_Base):
    def __init__(self, padre, etiqueta, minimo, maximo, valor, unidad="", comando=None,
                 bg=PANEL_CUERPO, escala=1, decimales=0, fmt=None):
        super().__init__(padre, 22, bg)
        self.etiqueta, self.min, self.max, self.unidad, self.cmd = etiqueta, minimo, maximo, unidad, comando
        self.escala, self.decimales, self.fmt = escala, decimales, fmt
        self.valor = max(minimo, min(maximo, int(valor)))
        self.mov, self.entry, self.sobre = False, None, False
        self.bind("<Enter>", lambda e: self._hover(True))
        self.bind("<Leave>", lambda e: self._hover(False))
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<B1-Motion>", self._mov)
        self.bind("<ButtonRelease-1>", self._soltar)
        self.bind("<Double-Button-1>", self._doble)

    def _hover(self, v):
        self.sobre = v
        self.pintar()

    def get(self):
        return self.valor

    def set(self, v):
        self.valor = max(self.min, min(self.max, int(round(float(v)))))
        self.pintar()

    def _numero(self):
        if self.escala != 1:
            return f"{self.valor / self.escala:.{self.decimales}f}"
        return str(self.valor)

    def _texto_valor(self):
        if self.fmt:
            return self.fmt(self.valor)
        return f"{self._numero()}{self.unidad}"

    def _desde_x(self, x):
        w = max(1, self.winfo_width())
        return self.min + (self.max - self.min) * min(1.0, max(0.0, x / w))

    def _press(self, e):
        self.mov = True
        self.set(self._desde_x(e.x))

    def _mov(self, e):
        if self.mov:
            self.set(self._desde_x(e.x))

    def _soltar(self, e):
        if self.mov:
            self.mov = False
            if self.cmd:
                self.cmd(self.valor)

    def _doble(self, e):
        if self.entry is not None:
            return
        en = tk.Entry(self, justify="center", bg=CAMPO, fg=TEXTO, insertbackground=TEXTO,
                      relief="flat", font=FUENTE, bd=0, highlightthickness=1,
                      highlightbackground=AZUL, highlightcolor=AZUL)
        en.insert(0, self._numero())
        en.select_range(0, "end")
        self.entry = en
        win = self.create_window(0, 0, anchor="nw", window=en,
                                 width=self.winfo_width(), height=self.winfo_height())

        def fin(aplicar):
            if self.entry is None:
                return
            self.entry = None
            texto = en.get()
            self.delete(win)
            en.destroy()
            if aplicar:
                try:
                    self.set(float(texto.replace(",", ".")) * self.escala)
                    if self.cmd:
                        self.cmd(self.valor)
                except ValueError:
                    pass
            self.pintar()

        en.bind("<Return>", lambda ev: fin(True))
        en.bind("<Escape>", lambda ev: fin(False))
        en.bind("<FocusOut>", lambda ev: fin(True))
        en.focus_set()

    def pintar(self):
        self.delete("g")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 10:
            return
        rrect(self, 1, 1, w - 1, h - 1, 4, fill=WIDGET_H if self.sobre else WIDGET,
              outline="", tags="g")
        frac = (self.valor - self.min) / float(self.max - self.min)
        if frac > 0:
            rrect(self, 1, 1, max(10, 1 + (w - 2) * frac), h - 1, 4,
                  fill=AZUL_H if self.sobre else AZUL, outline="", tags="g")
        self.create_text(10, h / 2, text=self.etiqueta, anchor="w", fill=TEXTO, font=FUENTE, tags="g")
        self.create_text(w - 10, h / 2, text=self._texto_valor(), anchor="e",
                         fill=TEXTO, font=FUENTE, tags="g")


class Interruptor(_Base):
    def __init__(self, padre, texto, valor, comando=None, bg=PANEL_CUERPO):
        super().__init__(padre, 22, bg)
        self.texto, self.valor, self.cmd, self.sobre = texto, bool(valor), comando, False
        self.bind("<Enter>", lambda e: self._hover(True))
        self.bind("<Leave>", lambda e: self._hover(False))
        self.bind("<ButtonRelease-1>", self._click)

    def _hover(self, v):
        self.sobre = v
        self.pintar()

    def get(self):
        return self.valor

    def set(self, v):
        self.valor = bool(v)
        self.pintar()

    def _click(self, e):
        self.valor = not self.valor
        self.pintar()
        if self.cmd:
            self.cmd(self.valor)

    def pintar(self):
        self.delete("all")
        h = self.winfo_height()
        if self.winfo_width() < 10:
            return
        y0 = (h - 14) / 2
        rrect(self, 2, y0, 16, y0 + 14, 3, outline="",
              fill=(AZUL_H if self.sobre else AZUL) if self.valor else (WIDGET_H if self.sobre else WIDGET))
        if self.valor:
            self.create_line(5, y0 + 7, 8, y0 + 10, 13, y0 + 4, fill="#ffffff", width=2)
        self.create_text(26, h / 2, text=self.texto, anchor="w", fill=TEXTO, font=FUENTE)


class Segmentado(_Base):
    def __init__(self, padre, opciones, valor, comando=None, bg=PANEL_CUERPO, ancho=None):
        super().__init__(padre, 24, bg, ancho)
        self.opciones, self.valor, self.cmd, self.sobre = list(opciones), valor, comando, None
        self.bind("<Motion>", lambda e: self._hover(self._indice(e.x)))
        self.bind("<Leave>", lambda e: self._hover(None))
        self.bind("<ButtonRelease-1>", self._click)

    def get(self):
        return self.valor

    def set(self, v):
        self.valor = v
        self.pintar()

    def _indice(self, x):
        w = max(1, self.winfo_width())
        return min(len(self.opciones) - 1, max(0, int(x / (w / len(self.opciones)))))

    def _hover(self, i):
        if i != self.sobre:
            self.sobre = i
            self.pintar()

    def _click(self, e):
        v = self.opciones[self._indice(e.x)]
        if v != self.valor:
            self.valor = v
            self.pintar()
            if self.cmd:
                self.cmd(v)

    def pintar(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 10:
            return
        n = len(self.opciones)
        sw = (w - 2) / n
        rrect(self, 1, 1, w - 1, h - 1, 4, fill=WIDGET, outline="")
        for i, o in enumerate(self.opciones):
            x0, x1 = 1 + i * sw, 1 + (i + 1) * sw
            if o == self.valor:
                rrect(self, x0, 1, x1, h - 1, 4, fill=AZUL, outline="")
            elif i == self.sobre:
                rrect(self, x0, 1, x1, h - 1, 4, fill=WIDGET_H, outline="")
            if i > 0 and o != self.valor and self.opciones[i - 1] != self.valor:
                self.create_line(x0, 4, x0, h - 4, fill="#444444")
            self.create_text((x0 + x1) / 2, h / 2, text=o, fill=TEXTO, font=FUENTE)


class Desplegable(_Base):
    def __init__(self, padre, opciones, valor, comando=None, bg=PANEL_CUERPO, ancho=None):
        super().__init__(padre, 22, bg, ancho)
        self.opciones, self.valor, self.cmd, self.sobre = list(opciones), valor, comando, False
        self.bind("<Enter>", lambda e: self._hover(True))
        self.bind("<Leave>", lambda e: self._hover(False))
        self.bind("<ButtonPress-1>", self._abrir)

    def _hover(self, v):
        self.sobre = v
        self.pintar()

    def get(self):
        return self.valor

    def set(self, v):
        self.valor = v
        self.pintar()

    def _abrir(self, e):
        if Popup.top is not None and Popup.anclaje is self:
            Popup.cerrar()
            return
        items = [(o, "", lambda o=o: self._elegir(o)) for o in self.opciones]
        Popup.abrir(self, items, ancho=self.winfo_width())

    def _elegir(self, o):
        self.valor = o
        self.pintar()
        if self.cmd:
            self.cmd(o)

    def pintar(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 10:
            return
        rrect(self, 1, 1, w - 1, h - 1, 4, fill=WIDGET_H if self.sobre else WIDGET, outline="")
        texto = self.valor
        maximo = max(4, int((w - 36) / 6.6))
        if len(texto) > maximo:
            texto = texto[:maximo - 1] + "…"
        self.create_text(10, h / 2, text=texto, anchor="w", fill=TEXTO, font=FUENTE)
        self.create_polygon(w - 18, h / 2 - 2, w - 10, h / 2 - 2, w - 14, h / 2 + 3, fill=TEXTO, outline="")


class Barra(_Base):
    """Barra de progreso / nivel."""

    def __init__(self, padre, color, bg=CABECERA, ancho=None):
        super().__init__(padre, 10, bg, ancho)
        self.color, self.frac = color, 0.0

    def set(self, f):
        f = max(0.0, min(1.0, f))
        if abs(f - self.frac) > 0.002:
            self.frac = f
            self.pintar()

    def pintar(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 6:
            return
        rrect(self, 0, 1, w, h - 1, 4, fill=CAMPO, outline="")
        if self.frac > 0:
            rrect(self, 0, 1, max(6, w * self.frac), h - 1, 4, fill=self.color, outline="")


class _CabPanel(_Base):
    def __init__(self, padre, panel):
        super().__init__(padre, 24, AREA)
        self.panel, self.titulo = panel, ""
        self.bind("<ButtonRelease-1>", lambda e: panel.alternar())

    def pintar(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 10:
            return
        rrect(self, 0, 1, w, h, 4, fill=PANEL_TIT, outline="")
        if self.panel.abierto:
            self.create_polygon(10, h / 2 - 3, 18, h / 2 - 3, 14, h / 2 + 3, fill=TENUE, outline="")
        else:
            self.create_polygon(11, h / 2 - 5, 11, h / 2 + 5, 17, h / 2, fill=TENUE, outline="")
        self.create_text(28, h / 2 + 1, text=self.titulo, anchor="w", fill=TEXTO, font=FUENTE_B)


class Panel(tk.Frame):
    def __init__(self, padre, titulo, abierto=True):
        super().__init__(padre, bg=AREA)
        self.abierto = abierto
        self.cab = _CabPanel(self, self)
        self.cab.titulo = titulo
        self.cab.pack(fill="x")
        self.cuerpo = tk.Frame(self, bg=PANEL_CUERPO)
        if abierto:
            self.cuerpo.pack(fill="x")

    def poner_titulo(self, t):
        self.cab.titulo = t
        self.cab.pintar()

    def alternar(self):
        self.abierto = not self.abierto
        if self.abierto:
            self.cuerpo.pack(fill="x")
        else:
            self.cuerpo.pack_forget()
        self.cab.pintar()


def fila(w, py=3):
    w.pack(fill="x", padx=10, pady=py)
    return w


class Rollo(tk.Canvas):
    GUTTER, REGLA, SB, PAD = 72, 22, 12, 14
    LANES = list(motor.PERCUSION)
    ALTO_LANE = 48

    def __init__(self, padre, app):
        super().__init__(padre, bg=ROLLO_BG, highlightthickness=0, bd=0, takefocus=1)
        self.app = app
        self.cancion = None
        self.pps, self.t0 = 60.0, 0.0
        self.alto_fila, self.p_sup = 16, 80
        self.sel = set()
        self.cursor_t = None
        self.div = REJILLAS.get(app.cfg["rejilla"], 4)
        self.drag = None
        self.undo, self.redo = [], []
        self._ajustar_pend = True
        self._sb = (0, 0)

        self.bind("<Configure>", self._configure)
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<B1-Motion>", self._mov)
        self.bind("<ButtonRelease-1>", self._soltar)
        self.bind("<Double-Button-1>", self._doble)
        for b in (2, 3):
            self.bind(f"<ButtonPress-{b}>", self._pan_ini)
            self.bind(f"<B{b}-Motion>", self._mov)
            self.bind(f"<ButtonRelease-{b}>", self._soltar)
        self.bind("<Motion>", self._hover)
        self.bind("<MouseWheel>", self._rueda)
        self.bind("<Button-4>", lambda e: self._rueda(e, 1))
        self.bind("<Button-5>", lambda e: self._rueda(e, -1))
        self.bind("<Key>", self._tecla)

    def copiar_estado(self, otro):
        self.cancion, self.sel = otro.cancion, otro.sel
        self.undo, self.redo, self.div = otro.undo, otro.redo, otro.div
        self.pps, self.t0, self.p_sup = otro.pps, otro.t0, otro.p_sup
        self._ajustar_pend = otro._ajustar_pend

    @property
    def perc(self):
        return self.cancion is not None and self.cancion.es_percusion

    def paso(self):
        return 60.0 / self.cancion.ajustes.bpm / self.div

    def alto(self):
        return self.ALTO_LANE if self.perc else self.alto_fila

    def x_de_t(self, t):
        return self.GUTTER + self.PAD + (t - self.t0) * self.pps

    def t_de_x(self, x):
        return self.t0 + (x - self.GUTTER - self.PAD) / self.pps

    def y_sup(self, p):
        if self.perc:
            i = self.LANES.index(p) if p in self.LANES else len(self.LANES) - 1
            return self.REGLA + i * self.ALTO_LANE
        return self.REGLA + (self.p_sup - p) * self.alto_fila

    def pitch_en(self, y):
        fila_ = int((y - self.REGLA) // self.alto())
        if self.perc:
            return self.LANES[min(max(fila_, 0), len(self.LANES) - 1)]
        return int(min(127, max(0, self.p_sup - fila_)))

    def _indice_lane(self, y):
        return min(max(int((y - self.REGLA) // self.ALTO_LANE), 0), len(self.LANES) - 1)

    def _snap(self, t):
        return round(t / self.paso()) * self.paso()

    def nueva_cancion(self, c):
        self.cancion = c
        self.sel, self.undo, self.redo, self.drag = set(), [], [], None
        self.ajustar_vista()

    def _configure(self, e):
        if self._ajustar_pend:
            self.ajustar_vista()
        else:
            self.redibujar()

    def ajustar_vista(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 100 or h < 100:
            self._ajustar_pend = True
            return
        self._ajustar_pend = False
        c = self.cancion
        dur = c.duracion if c else 8.0
        self.pps = max(4.0, min(400.0, (w - self.GUTTER - self.PAD - 24) / max(dur, 1.0)))
        self.t0 = 0.0
        if c and c.notas and not c.es_percusion:
            self.ajustar_vertical()
        else:
            self.p_sup = 76
        self.redibujar()

    def ajustar_vertical(self):
        c, h = self.cancion, self.winfo_height()
        if c is None or c.es_percusion or not c.notas or h < 100:
            return
        ps = [n.pitch for n in c.notas]
        lo, hi = min(ps) - 3, max(ps) + 3
        rango = hi - lo + 1
        disp = h - self.REGLA - self.SB
        self.alto_fila = max(8, min(16, disp // rango))
        filas = max(4, int(disp // self.alto_fila))
        self.p_sup = int(min(127, hi + max(0, (filas - rango) // 2) if rango <= filas else hi))

    def mostrar_notas(self, notas):
        if self.perc or not notas:
            return
        filas = max(1, int((self.winfo_height() - self.REGLA - self.SB) // self.alto_fila))
        hi, lo = max(n.pitch for n in notas), min(n.pitch for n in notas)
        if hi > self.p_sup:
            self.p_sup = int(min(127, hi + 1))
        elif lo < self.p_sup - filas + 1:
            self.p_sup = int(min(127, lo + filas - 1))

    def transponer_historial(self, delta):
        for pila in (self.undo, self.redo):
            for i, foto in enumerate(pila):
                pila[i] = [(int(min(127, max(0, p + delta))), s, e, v) for p, s, e, v in foto]

    def _limitar(self):
        if self.cancion is None:
            return
        vis = (self.winfo_width() - self.GUTTER) / self.pps
        self.t0 = max(0.0, min(self.t0, self.cancion.duracion + 2 - vis * 0.25))

    def mover_cabezal(self, t):
        self.cursor_t = t
        w = self.winfo_width()
        if t is not None and self.x_de_t(t) > w - 10:
            self.t0 = max(0.0, t - 0.1 * (w - self.GUTTER) / self.pps)
            self.redibujar()
            return
        self._cabezal()

    def redibujar(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 50 or h < 50:
            return
        G, R, SB = self.GUTTER, self.REGLA, self.SB
        c = self.cancion
        if c is None:
            self.create_text(G + (w - G) / 2, h / 2 - 12, text=t("rollo.vacio_titulo"),
                             fill=TEXTO, font=(FAM, 15, "bold"))
            self.create_text(G + (w - G) / 2, h / 2 + 16,
                             text=t("rollo.vacio_sub"),
                             fill=TENUE, font=(FAM, 10))
            self.create_rectangle(0, 0, w, R, fill=CABECERA, outline="")
            self.create_rectangle(0, R, G, h, fill=CABECERA, outline="")
            return
        perc = c.es_percusion
        alto = self.alto()
        zona_fin = h - SB

        if perc:
            for i in range(len(self.LANES)):
                y0 = R + i * alto
                self.create_rectangle(G, y0, w, min(y0 + alto, zona_fin),
                                      fill=FILA_B if i % 2 == 0 else FILA_N, outline="")
                self.create_line(G, y0 + alto, w, y0 + alto, fill=REJ_BAR)
        else:
            esc = {(c.raiz + i) % 12 for i in motor.ESCALAS[c.escala]}
            for i in range(int((zona_fin - R) // alto) + 2):
                p = self.p_sup - i
                y0 = R + i * alto
                if p < 0 or y0 >= zona_fin:
                    break
                pc, negra = p % 12, p % 12 in (1, 3, 6, 8, 10)
                if pc == c.raiz:
                    col = FILA_RAIZ
                elif pc in esc:
                    col = FILA_ESC_N if negra else FILA_ESC_B
                else:
                    col = FILA_N if negra else FILA_B
                self.create_rectangle(G, y0, w, min(y0 + alto, zona_fin), fill=col, outline="")
                self.create_line(G, y0, w, y0, fill="#1c1c1c" if pc in (0, 5) else "#2a2a2a")

        beat = 60.0 / c.ajustes.bpm
        paso_g = beat / 4
        t_ini, t_fin = max(0.0, self.t_de_x(G)), self.t_de_x(w)
        px16 = paso_g * self.pps
        for k in range(int(t_ini // paso_g), int(t_fin // paso_g) + 2):
            x = self.x_de_t(k * paso_g)
            if x < G:
                continue
            if k % 16 == 0:
                col = REJ_BAR
            elif k % 4 == 0:
                if px16 * 4 < 8:
                    continue
                col = REJ_BEAT
            else:
                if px16 < 14:
                    continue
                col = REJ_16
            self.create_line(x, R, x, zona_fin, fill=col)

        for n in c.notas:
            if n.end < t_ini or n.start > t_fin:
                continue
            y0 = self.y_sup(n.pitch)
            if y0 + alto < R or y0 > zona_fin:
                continue
            sel = id(n) in self.sel
            x0 = self.x_de_t(n.start)
            if perc:
                cy, r = y0 + alto / 2, 5 + 7 * n.velocity / 127.0
                self.create_polygon(x0, cy - r, x0 + r, cy, x0, cy + r, x0 - r, cy,
                                    fill=NOTA_SEL if sel else NOTA,
                                    outline=NOTA_SEL_BORDE if sel else NOTA_BORDE, width=1)
            else:
                x1 = max(self.x_de_t(n.end), x0 + 3)
                self.create_rectangle(x0, y0 + 1, x1, y0 + alto - 1,
                                      fill=NOTA_SEL if sel else NOTA,
                                      outline=NOTA_SEL_BORDE if sel else NOTA_BORDE)

        d = self.drag
        if d and d["modo"] == "caja":
            self.create_rectangle(d["x0"], d["y0"], d["x1"], d["y1"], outline="#ffffff", dash=(3, 3))

        self.create_rectangle(0, R, G, h, fill=CABECERA, outline="")
        if perc:
            for i, p in enumerate(self.LANES):
                y0 = R + i * alto
                self.create_rectangle(0, y0, G, y0 + alto, fill=TECLA_B, outline="#2a2a2a")
                self.create_text(G - 8, y0 + alto / 2, text=motor.nombre_percusion(p), anchor="e",
                                 fill=TEXTO, font=FUENTE)
        else:
            for i in range(int((zona_fin - R) // alto) + 2):
                p = self.p_sup - i
                y0 = R + i * alto
                if p < 0 or y0 >= zona_fin:
                    break
                pc = p % 12
                if pc in (1, 3, 6, 8, 10):
                    self.create_rectangle(0, y0, G, y0 + alto, fill=TECLA_B, outline="#2a2a2a")
                    self.create_rectangle(0, y0 + 1, G * 0.6, y0 + alto - 1, fill=TECLA_N, outline="")
                else:
                    self.create_rectangle(0, y0, G, y0 + alto, fill=TECLA_B, outline="#2a2a2a")
                if pc == 0 or pc == c.raiz:
                    self.create_text(G - 6, y0 + alto / 2, text=f"{motor.nombre_nota(pc)}{p // 12 - 1}",
                                     anchor="e", fill=AZUL_H if pc == c.raiz else TEXTO,
                                     font=(FAM, 8))

        self.create_rectangle(0, 0, w, R, fill=CABECERA, outline="")
        self.create_line(0, R, w, R, fill="#1c1c1c")
        self.create_text(8, R / 2, text=t("rollo.compas"), anchor="w", fill=TENUE, font=(FAM, 8))
        bar = 4 * beat
        for k in range(max(0, int(t_ini // beat) - 1), int(t_fin // beat) + 2):
            x = self.x_de_t(k * beat)
            if x < G or x > w:
                continue
            if k % 4 == 0:
                self.create_line(x, R - 10, x, R, fill=TENUE)
                self.create_text(x + 4, R / 2 - 1, text=str(k // 4 + 1), anchor="w",
                                 fill=TEXTO, font=(FAM, 8))
            elif beat * self.pps >= 14:
                self.create_line(x, R - 5, x, R, fill=APAGADO)
        self.create_rectangle(0, 0, G, R, fill=CABECERA, outline="")
        self.create_text(8, R / 2, text=t("rollo.compas"), anchor="w", fill=TENUE, font=(FAM, 8))

        self.create_rectangle(G, zona_fin, w, h, fill="#222222", outline="")
        total = max(c.duracion + 2, (w - G) / self.pps)
        ancho = w - G
        x0 = G + ancho * (self.t0 / total)
        x1 = x0 + ancho * min(1.0, ((w - G) / self.pps) / total)
        self._sb = (x0, max(x1, x0 + 20))
        rrect(self, x0 + 1, zona_fin + 2, self._sb[1] - 1, h - 2, 4, fill="#5a5a5a", outline="")
        self._cabezal()

    def _cabezal(self):
        self.delete("cab")
        t = self.cursor_t
        if t is None or self.cancion is None:
            return
        x = self.x_de_t(t)
        if x < self.GUTTER or x > self.winfo_width():
            return
        h = self.winfo_height()
        self.create_line(x, self.REGLA, x, h - self.SB, fill=AZUL_H, width=2, tags="cab")
        rrect(self, x - 22, 3, x + 22, self.REGLA - 3, 4, fill=AZUL, outline="", tags="cab")
        self.create_text(x, self.REGLA / 2, text=f"{int(t // 60)}:{t % 60:04.1f}", fill="#ffffff",
                         font=(FAM, 8, "bold"), tags="cab")

    def _hit(self, x, y):
        c = self.cancion
        for n in reversed(c.notas):
            x0 = self.x_de_t(n.start)
            if c.es_percusion:
                cy = self.y_sup(n.pitch) + self.ALTO_LANE / 2
                r = 7 + 7 * n.velocity / 127.0
                if abs(x - x0) <= r and abs(y - cy) <= r:
                    return n, "cuerpo"
            else:
                x1 = max(self.x_de_t(n.end), x0 + 3)
                y0 = self.y_sup(n.pitch)
                if x0 - 1 <= x <= x1 + 1 and y0 <= y <= y0 + self.alto_fila:
                    return n, ("borde" if (x1 - x <= 6 and x1 - x0 >= 12) else "cuerpo")
        return None, None

    def _sel_caja(self):
        d, c = self.drag, self.cancion
        xa, xb = sorted((d["x0"], d["x1"]))
        ya, yb = sorted((d["y0"], d["y1"]))
        nueva = set(d["previa"]) if d["aditivo"] else set()
        for n in c.notas:
            x0 = self.x_de_t(n.start)
            x1 = x0 if c.es_percusion else self.x_de_t(n.end)
            y0 = self.y_sup(n.pitch)
            if x1 >= xa and x0 <= xb and y0 + self.alto() >= ya and y0 <= yb:
                nueva.add(id(n))
        self.sel = nueva

    def _hover(self, e):
        if self.cancion is None or self.drag:
            return
        cur = "arrow"
        if self.REGLA < e.y < self.winfo_height() - self.SB and e.x > self.GUTTER:
            n, zona = self._hit(e.x, e.y)
            if n is not None:
                cur = "sb_h_double_arrow" if zona == "borde" else "fleur"
        self.configure(cursor=cur)

    def _press(self, e):
        self.focus_set()
        c = self.cancion
        if c is None:
            return
        if e.y > self.winfo_height() - self.SB:
            self.drag = {"modo": "sb", "x": e.x, "t0": self.t0}
            return
        if e.y < self.REGLA or e.x < self.GUTTER:
            return
        n, zona = self._hit(e.x, e.y)
        shift = bool(e.state & 0x1)
        if n is not None:
            if shift:
                self.sel ^= {id(n)}
                self.redibujar()
                return
            if id(n) not in self.sel:
                self.sel = {id(n)}
            orig = [(m, m.start, m.end, m.pitch) for m in c.notas if id(m) in self.sel]
            self.drag = {"modo": "redim" if zona == "borde" else "mover", "prim": n,
                         "x": e.x, "y": e.y, "t": self.t_de_x(e.x), "orig": orig,
                         "foto": self._foto(), "cambio": False}
        else:
            if not shift:
                self.sel = set()
            self.drag = {"modo": "caja", "x0": e.x, "y0": e.y, "x1": e.x, "y1": e.y,
                         "aditivo": shift, "previa": set(self.sel)}
        self.redibujar()

    def _pan_ini(self, e):
        if self.cancion is not None:
            self.focus_set()
            self.drag = {"modo": "pan", "x": e.x, "y": e.y, "t0": self.t0, "p": self.p_sup}
            self.configure(cursor="hand2")

    def _mov(self, e):
        d, c = self.drag, self.cancion
        if not d or c is None:
            return
        m, w = d["modo"], self.winfo_width()
        if m == "caja":
            d["x1"], d["y1"] = e.x, e.y
            self._sel_caja()
        elif m == "sb":
            total = max(c.duracion + 2, (w - self.GUTTER) / self.pps)
            self.t0 = d["t0"] + (e.x - d["x"]) / (w - self.GUTTER) * total
            self._limitar()
        elif m == "pan":
            self.t0 = d["t0"] - (e.x - d["x"]) / self.pps
            self._limitar()
            if not self.perc:
                self.p_sup = int(min(127, max(12, d["p"] + round((e.y - d["y"]) / self.alto_fila))))
        elif m == "mover":
            self._arrastrar_mover(d, e)
        elif m == "redim":
            self._arrastrar_redim(d, e)
        self.redibujar()

    def _marcar_cambio(self, d):
        if not d["cambio"]:
            d["cambio"] = True
            self.undo.append(d["foto"])
            del self.undo[:-100]
            self.redo.clear()

    def _arrastrar_mover(self, d, e):
        paso, prim = self.paso(), d["prim"]
        s0 = next(o[1] for o in d["orig"] if o[0] is prim)
        dt = self._snap(s0 + self.t_de_x(e.x) - d["t"]) - s0
        dt = max(dt, -min(o[1] for o in d["orig"]))
        if self.perc:
            di = self._indice_lane(e.y) - self._indice_lane(d["y"])
            nuevo = {id(o[0]): self.LANES[min(max(self.LANES.index(o[3]) + di, 0), len(self.LANES) - 1)]
                     for o in d["orig"]}
        else:
            dp = self.pitch_en(e.y) - self.pitch_en(d["y"])
            dp = max(-min(o[3] for o in d["orig"]), min(127 - max(o[3] for o in d["orig"]), dp))
            nuevo = {id(o[0]): o[3] + dp for o in d["orig"]}
        if abs(dt) > 1e-9 or any(nuevo[id(o[0])] != o[3] for o in d["orig"]):
            self._marcar_cambio(d)
        for n, s, en, p in d["orig"]:
            n.start, n.end, n.pitch = s + dt, en + dt, nuevo[id(n)]

    def _arrastrar_redim(self, d, e):
        paso, prim = self.paso(), d["prim"]
        e0 = next(o[2] for o in d["orig"] if o[0] is prim)
        de = self._snap(e0 + self.t_de_x(e.x) - d["t"]) - e0
        if abs(de) > 1e-9:
            self._marcar_cambio(d)
        for n, s, en, p in d["orig"]:
            n.end = max(s + paso, en + de)

    def _soltar(self, e):
        d, self.drag = self.drag, None
        if d and d["modo"] in ("mover", "redim") and d["cambio"]:
            self.app.notas_cambiaron()
        self.redibujar()

    def _doble(self, e):
        c = self.cancion
        if c is None:
            return
        if (e.y < self.REGLA or e.x < self.GUTTER or e.y > self.winfo_height() - self.SB
                or self._hit(e.x, e.y)[0] is not None):
            self._press(e)
            return
        paso = self.paso()
        ini = max(0.0, math.floor(self.t_de_x(e.x) / paso + 1e-9) * paso)
        p = self.pitch_en(e.y)
        if c.es_percusion and any(abs(m.start - ini) < 1e-6 and m.pitch == p for m in c.notas):
            return
        self._push()
        nueva = pretty_midi.Note(90, p, ini, ini + (paso if c.es_percusion else paso * self.div))
        c.notas.append(nueva)
        self.sel = {id(nueva)}
        self.app.notas_cambiaron()
        self.redibujar()

    def _rueda(self, e, d=None):
        if self.cancion is None:
            return
        if d is None:
            d = 1 if e.delta > 0 else -1
        w = self.winfo_width()
        if e.state & 0x4:
            if not self.perc:
                self.p_sup = int(min(127, max(12, self.p_sup + d * 3)))
        elif e.state & 0x1:
            self.t0 -= d * (w - self.GUTTER) / self.pps * 0.12
            self._limitar()
        else:
            tc = self.t_de_x(e.x)
            self.pps = max(4.0, min(1500.0, self.pps * (1.18 ** d)))
            self.t0 = max(0.0, tc - (e.x - self.GUTTER - self.PAD) / self.pps)
            self._limitar()
        self.redibujar()

    def _tecla(self, e):
        c = self.cancion
        if c is None:
            return
        k, shift = e.keysym, bool(e.state & 0x1)
        if k in ("Delete", "BackSpace"):
            self.borrar()
        elif k == "Escape":
            self.sel = set()
            self.redibujar()
        elif k == "Home":
            self.ajustar_vista()
        elif k in ("Up", "Down"):
            self.transponer_sel((1 if k == "Up" else -1) * (12 if shift and not self.perc else 1))
        elif k in ("Left", "Right"):
            self.desplazar_sel(-1 if k == "Left" else 1)

    def _foto(self):
        return [(n.pitch, n.start, n.end, n.velocity) for n in self.cancion.notas]

    def _push(self):
        self.undo.append(self._foto())
        del self.undo[:-100]
        self.redo.clear()

    def _restaurar(self, foto):
        self.cancion.notas = [pretty_midi.Note(v, p, s, e) for p, s, e, v in foto]
        self.sel = set()

    def deshacer(self):
        if self.cancion and self.undo:
            self.redo.append(self._foto())
            self._restaurar(self.undo.pop())
            self.app.notas_cambiaron()
            self.redibujar()

    def rehacer(self):
        if self.cancion and self.redo:
            self.undo.append(self._foto())
            self._restaurar(self.redo.pop())
            self.app.notas_cambiaron()
            self.redibujar()

    def seleccionar_todo(self):
        if self.cancion:
            self.sel = {id(n) for n in self.cancion.notas}
            self.redibujar()

    def borrar(self):
        c = self.cancion
        if not c or not self.sel:
            return
        self._push()
        c.notas = [n for n in c.notas if id(n) not in self.sel]
        self.sel = set()
        self.app.notas_cambiaron()
        self.redibujar()

    def _sel_notas(self):
        return [n for n in self.cancion.notas if id(n) in self.sel]

    def transponer_sel(self, d):
        sel = self._sel_notas()
        if not sel:
            return
        self._push()
        for n in sel:
            if self.perc:
                i = self.LANES.index(n.pitch) - d
                n.pitch = self.LANES[min(max(i, 0), len(self.LANES) - 1)]
            else:
                n.pitch = int(min(127, max(0, n.pitch + d)))
        self.mostrar_notas(sel)
        self.app.notas_cambiaron()
        self.redibujar()

    def desplazar_sel(self, d):
        sel = self._sel_notas()
        if not sel:
            return
        dt = max(d * self.paso(), -min(n.start for n in sel))
        self._push()
        for n in sel:
            n.start += dt
            n.end += dt
        self.app.notas_cambiaron()
        self.redibujar()


class Ventana(tk.Toplevel):
    def __init__(self, padre, titulo, texto, ancho=600, alto=540):
        super().__init__(padre)
        self.title(titulo)
        self.configure(bg=AREA)
        self.transient(padre)
        self.minsize(380, 260)
        x = padre.winfo_rootx() + max(0, (padre.winfo_width() - ancho) // 2)
        y = padre.winfo_rooty() + max(0, (padre.winfo_height() - alto) // 3)
        self.geometry(f"{ancho}x{alto}+{x}+{y}")

        cab = tk.Frame(self, bg=CABECERA, height=34)
        cab.pack(fill="x")
        cab.pack_propagate(False)
        tk.Label(cab, text=titulo, bg=CABECERA, fg=TEXTO, font=FUENTE_B).pack(side="left", padx=14)

        pie = tk.Frame(self, bg=AREA, height=46)
        pie.pack(side="bottom", fill="x")
        pie.pack_propagate(False)
        Boton(pie, t("dlg.cerrar"), self.destroy, bg=AREA, ancho=110, alto=28).pack(
            side="right", padx=14, pady=9)

        marco = tk.Frame(self, bg=VENTANA, padx=1, pady=1)
        marco.pack(fill="both", expand=True, padx=10, pady=(10, 0))
        txt = tk.Text(marco, wrap="word", bg=PANEL_CUERPO, fg=TEXTO, relief="flat", bd=0,
                      padx=20, pady=14, font=FUENTE, highlightthickness=0, cursor="arrow",
                      spacing1=2, spacing3=3, selectbackground=AZUL, insertwidth=0)
        txt.pack(fill="both", expand=True)
        txt.tag_configure("h", font=(FAM, 11, "bold"), spacing1=12, spacing3=4)
        for linea in texto.split("\n"):
            if linea.startswith("# "):
                txt.insert("end", linea[2:] + "\n", "h")
            else:
                txt.insert("end", linea + "\n")
        txt.configure(state="disabled")
        self.bind("<Escape>", lambda e: self.destroy())
        txt.focus_set()


class Splash(tk.Toplevel):

    def __init__(self, raiz, ruta, al_cerrar):
        super().__init__(raiz)
        self.overrideredirect(True)
        self.configure(bg=BARRA)
        img = tk.PhotoImage(file=str(ruta))
        pw, ph = self.winfo_screenwidth(), self.winfo_screenheight()
        k = 1
        while img.width() // k > pw * 0.8 or img.height() // k > ph * 0.7:
            k += 1
        self._img = img.subsample(k, k) if k > 1 else img
        tk.Label(self, image=self._img, bd=0, bg=BARRA).pack()
        self.lbl = tk.Label(self, text="", bg=BARRA, fg=TENUE, font=FUENTE, anchor="w",
                            padx=12, pady=5)
        self.lbl.pack(fill="x")
        self.bind("<Button-1>", lambda e: al_cerrar())
        self.update_idletasks()
        self.centrar()
        self.lift()
        self.update()
        self.centrar()

    def centrar(self):
        w, h = self.winfo_reqwidth(), self.winfo_reqheight()
        self.geometry(f"+{(self.winfo_screenwidth() - w) // 2}+{(self.winfo_screenheight() - h) // 2}")

    def estado(self, texto):
        self.lbl.configure(text=texto.strip())

    def destroy(self):
        super().destroy()
        self._img = None


class Desplazable(tk.Frame):
    def __init__(self, padre, bg=AREA):
        super().__init__(padre, bg=bg)
        self.cv = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0, yscrollincrement=16)
        self.ind = tk.Canvas(self, bg=bg, width=6, highlightthickness=0, bd=0)
        self.ind.pack(side="right", fill="y")
        self.cv.pack(side="left", fill="both", expand=True)
        self.interior = tk.Frame(self.cv, bg=bg)
        self._win = self.cv.create_window(0, 0, window=self.interior, anchor="nw")
        self.interior.bind("<Configure>", self._ajustar)
        self.cv.bind("<Configure>", self._ajustar)

    def _ajustar(self, e=None):
        self.cv.configure(scrollregion=self.cv.bbox("all"))
        self.cv.itemconfigure(self._win, width=self.cv.winfo_width())
        self._indicador()

    def _indicador(self):
        self.ind.delete("all")
        a, b = self.cv.yview()
        if b - a >= 0.999:
            return
        h = self.ind.winfo_height()
        rrect(self.ind, 1, h * a + 2, 5, h * b - 2, 2, fill="#5a5a5a", outline="")

    def rueda(self, d):
        self.cv.yview_scroll(-d * 3, "units")
        self._indicador()


class App(tk.Tk):
    SPLASH_MIN = 1.8

    def __init__(self):
        super().__init__()
        self.withdraw()
        self.cfg = cargar_ajustes()
        self.cfg["idioma"] = i18n.cargar(self.cfg["idioma"])
        self.title(t("app.titulo"))
        self._poner_icono()
        self.geometry("1280x780")
        self.minsize(1060, 660)
        self.configure(bg=VENTANA)

        self.cola = queue.Queue()
        self.cruda = None
        self.cancion = None
        self.ruta_audio = None
        self.grabando = self.ocupado = self.pendiente = self.reproduciendo = False
        self.parar_evt = threading.Event()
        self._nivel = self._nivel_vis = 0.0
        self._regen_id = self._render_id = None
        self.t_play0 = 0.0
        self.motor_listo = False
        self._estado = ("", None)

        self.splash = self._crear_splash()
        self.t_splash = time.monotonic()
        self._mics = motor.listar_microfonos()
        self._construir()
        self._mostrar_grupos()
        self._habilitar()

        self.bind_all("<Button-1>", Popup.fuera, add="+")
        self.bind_all("<Control-z>", lambda e: self._atajo(self.rollo.deshacer))
        self.bind_all("<Control-y>", lambda e: self._atajo(self.rollo.rehacer))
        self.bind_all("<Control-Z>", lambda e: self._atajo(self.rollo.rehacer))
        self.bind_all("<Control-a>", lambda e: self._atajo(self.rollo.seleccionar_todo))
        self.bind_all("<space>", lambda e: self._atajo(self.alternar_reproduccion))
        self.bind_all("<F1>", lambda e: self.mostrar_ayuda())
        self.bind_all("<MouseWheel>", self._rueda_global, add="+")
        self.bind_all("<Button-4>", lambda e: self._rueda_global(e, 1), add="+")
        self.bind_all("<Button-5>", lambda e: self._rueda_global(e, -1), add="+")
        self.protocol("WM_DELETE_WINDOW", self._cerrar)
        threading.Thread(target=self._precargar, daemon=True).start()
        self.after(50, self._poll)
        if self.splash is None:
            self.deiconify()
        else:
            self.after(100, self._revisar_splash)

    def _poner_icono(self):
        """Icono de la ventana (esquina y barra de tareas): recursos/icono.ico en Windows,
        recursos/icono.png en Linux/Mac. Si no existe, el programa funciona igual."""
        try:
            ico = i18n.buscar("recursos/icono.ico")
            png = i18n.buscar("recursos/icono.png")
            if sys.platform.startswith("win") and ico is not None:
                self.iconbitmap(default=str(ico))
            elif png is not None:
                self._icono = tk.PhotoImage(file=str(png))
                self.iconphoto(True, self._icono)
        except Exception:
            pass

    def _atajo(self, fn):
        if isinstance(self.focus_get(), tk.Entry):
            return
        fn()

    def _crear_splash(self):
        ruta = i18n.buscar("recursos/splash.png")
        if ruta is None:
            return None
        try:
            sp = Splash(self, ruta, self._cerrar_splash)
            sp.estado(t("est.cargando"))
            sp.update()
            return sp
        except Exception:
            return None

    def _revisar_splash(self):
        if self.splash is None:
            return
        listo = self.motor_listo and time.monotonic() - self.t_splash >= self.SPLASH_MIN
        if listo:
            self._cerrar_splash()
        else:
            self.splash.estado(self._estado[0] or t("est.cargando"))
            self.after(100, self._revisar_splash)

    def _cerrar_splash(self):
        if self.splash is not None:
            try:
                self.splash.destroy()
            except Exception:
                pass
            self.splash = None
        self.deiconify()
        self.lift()

    def _construir(self):
        self.tipos = {t(f"modo.{c}"): c for c in TIPOS_CODIGOS}
        self.instr = {t(f"instr.{c}"): c for c in INSTR_CODIGOS}
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        self._barra_superior()

        centro = tk.Frame(self, bg=VENTANA)
        centro.grid(row=1, column=0, sticky="nsew", padx=3, pady=(2, 0))
        centro.grid_columnconfigure(0, weight=1)
        centro.grid_rowconfigure(0, weight=1)

        editor = tk.Frame(centro, bg=AREA)
        editor.grid(row=0, column=0, sticky="nsew", padx=(0, 2))
        self._cabecera_editor(editor)
        self.rollo = Rollo(editor, self)
        self.rollo.pack(fill="both", expand=True)

        lateral = tk.Frame(centro, bg=AREA, width=300)
        lateral.grid(row=0, column=1, sticky="ns")
        lateral.pack_propagate(False)
        self._lateral(lateral)

        self._transporte()
        self._barra_estado()

    @staticmethod
    def _etiqueta(mapa, codigo):
        return next((k for k, v in mapa.items() if v == codigo), next(iter(mapa)))

    def _menu_btn(self, padre, texto, items, lado="left", ancho_menu=200):
        b = tk.Label(padre, text=texto, bg=BARRA, fg=TEXTO, font=FUENTE, padx=10, pady=4)
        b.pack(side=lado)
        b.bind("<Enter>", lambda e: b.configure(bg="#3d3d3d"))
        b.bind("<Leave>", lambda e: b.configure(bg=BARRA))

        def abrir(e):
            if Popup.top is not None and Popup.anclaje is b:
                Popup.cerrar()
            else:
                Popup.abrir(b, items(), ancho=ancho_menu)
        b.bind("<ButtonPress-1>", abrir)
        return b

    def _barra_superior(self):
        barra = tk.Frame(self, bg=BARRA, height=28)
        barra.grid(row=0, column=0, sticky="ew")
        barra.pack_propagate(False)
        tk.Label(barra, text="◆", bg=BARRA, fg=NARANJA, font=(FAM, 11)).pack(side="left", padx=(10, 4))
        self._menu_btn(barra, t("menu.archivo"), lambda: [
            (t("archivo.grabar"), "", self.alternar_grabacion),
            (t("archivo.abrir"), "", self.abrir_audio),
            None,
            (t("archivo.guardar_midi"), "", self.guardar_midi),
            (t("archivo.guardar_wav"), "", self.guardar_wav),
            None,
            (t("archivo.salir"), "", self._cerrar)])
        self._menu_btn(barra, t("menu.editar"), lambda: [
            (t("editar.deshacer"), "Ctrl+Z", self.rollo.deshacer),
            (t("editar.rehacer"), "Ctrl+Y", self.rollo.rehacer),
            None,
            (t("editar.sel_todo"), "Ctrl+A", self.rollo.seleccionar_todo),
            (t("editar.borrar"), t("atajo.supr"), self.rollo.borrar)])
        self._menu_btn(barra, t("menu.ver"), lambda: [
            (t("ver.ajustar"), t("atajo.inicio"), self.rollo.ajustar_vista)])
        self._menu_btn(barra, t("menu.ayuda"), lambda: [
            (t("ayuda.ayuda"), "F1", self.mostrar_ayuda),
            (t("ayuda.creditos"), "", self.mostrar_creditos),
            (t("ayuda.acerca"), "", self.mostrar_acerca)])
        tk.Label(barra, text=t("app.titulo"), bg=BARRA, fg=TENUE, font=FUENTE).pack(side="right", padx=12)
        self._menu_btn(barra, f"{t('idioma.etiqueta')}: {i18n.nombre_actual()}  ▾", self._items_idioma,
                       lado="right", ancho_menu=170)

    def _items_idioma(self):
        return [(nombre, "✓" if cod == i18n.codigo() else "", lambda c=cod: self.cambiar_idioma(c))
                for cod, nombre in i18n.disponibles().items()]

    def _cabecera_editor(self, padre):
        cab = tk.Frame(padre, bg=CABECERA, height=32)
        cab.pack(fill="x")
        cab.pack_propagate(False)
        tk.Label(cab, text=t("editor.titulo"), bg=CABECERA, fg=TEXTO, font=FUENTE_B).pack(
            side="left", padx=(10, 14))
        self.btn_undo = Boton(cab, t("btn.deshacer"), lambda: self.rollo.deshacer(), bg=CABECERA, ancho=92)
        self.btn_redo = Boton(cab, t("btn.rehacer"), lambda: self.rollo.rehacer(), bg=CABECERA, ancho=88)
        self.btn_del = Boton(cab, t("btn.borrar"), lambda: self.rollo.borrar(), bg=CABECERA, ancho=80)
        for b in (self.btn_undo, self.btn_redo, self.btn_del):
            b.pack(side="left", padx=2, pady=4)
        tk.Label(cab, text=t("editor.rejilla"), bg=CABECERA, fg=TENUE, font=FUENTE).pack(
            side="left", padx=(16, 4))
        self.om_rejilla = Desplegable(cab, list(REJILLAS), self.cfg["rejilla"], self._cambio_rejilla,
                                      bg=CABECERA, ancho=70)
        self.om_rejilla.pack(side="left", pady=5)
        tk.Label(cab, text=t("editor.pista"), bg=CABECERA, fg=APAGADO, font=(FAM, 8)).pack(
            side="right", padx=12)

    def _opcion_av(self, padre, clave, minimo, maximo, valor, **kw):
        """Control de 'Ajustes MIDI avanzados' con su descripción debajo."""
        s = fila(Deslizador(padre, t(clave), minimo, maximo, valor, **kw), 2)
        tk.Label(padre, text=t(clave + ".desc"), bg=PANEL_CUERPO, fg=TENUE, font=(FAM, 8),
                 justify="left", anchor="w", wraplength=252).pack(fill="x", padx=10, pady=(0, 6))
        return s

    def _lateral(self, padre):
        cab = tk.Frame(padre, bg=CABECERA, height=32)
        cab.pack(fill="x")
        cab.pack_propagate(False)
        tk.Label(cab, text=t("prop.titulo"), bg=CABECERA, fg=TEXTO, font=FUENTE_B).pack(
            side="left", padx=10)
        self.desp = Desplazable(padre, AREA)
        self.desp.pack(fill="both", expand=True, padx=(5, 2), pady=5)
        cont = self.desp.interior

        p = Panel(cont, t("panel.entrada"))
        p.pack(fill="x", pady=(0, 5), padx=(0, 3))
        b = p.cuerpo
        tk.Frame(b, bg=PANEL_CUERPO, height=4).pack()
        self.seg_tipo = fila(Segmentado(b, list(self.tipos),
                                        self._etiqueta(self.tipos, self.cfg["tipo"]), self._cambio_tipo))
        self.s_bpm = fila(Deslizador(b, t("in.tempo"), 50, 180, self.cfg["bpm"], " BPM",
                                     self._cambio_rederivar))
        self.btn_bpm = fila(Boton(b, t("in.detectar"), self._detectar_bpm))
        self.s_dur = fila(Deslizador(b, t("in.duracion"), 5, 120, self.cfg["duracion"], " s"), 3)
        self.mic_map = {t("in.mic_defecto"): None}
        for idx, nombre in self._mics:
            self.mic_map[nombre] = idx
        actual = self.cfg["mic"] if self.cfg["mic"] in self.mic_map else t("in.mic_defecto")
        self.om_mic = fila(Desplegable(b, list(self.mic_map), actual))
        self.sw_conteo = fila(Interruptor(b, t("in.conteo"), self.cfg["solo_conteo"]))
        tk.Frame(b, bg=PANEL_CUERPO, height=4).pack()

        self.p_sonido = Panel(cont, t("panel.melodia"))
        self.p_sonido.pack(fill="x", pady=(0, 5), padx=(0, 3))
        b = self.p_sonido.cuerpo
        self.grp_mel = tk.Frame(b, bg=PANEL_CUERPO)
        tk.Frame(self.grp_mel, bg=PANEL_CUERPO, height=4).pack()
        self.om_instr = fila(Desplegable(self.grp_mel, list(self.instr),
                                         self._etiqueta(self.instr, self.cfg["instrumento"]),
                                         self._cambio_timbre))
        f_oct = tk.Frame(self.grp_mel, bg=PANEL_CUERPO)
        f_oct.pack(fill="x", padx=10, pady=3)
        tk.Label(f_oct, text=t("son.octava"), bg=PANEL_CUERPO, fg=TEXTO, font=FUENTE).pack(side="left")
        self.seg_oct = Segmentado(f_oct, ["-1", "0", "+1"], self.cfg["octava"], self._cambio_octava,
                                  ancho=130)
        self.seg_oct.pack(side="right")
        self.sw_ajustar = fila(Interruptor(self.grp_mel, t("son.ajustar"),
                                           self.cfg["ajustar"], self._cambio_rederivar))
        tk.Frame(self.grp_mel, bg=PANEL_CUERPO, height=4).pack()

        self.grp_perc = tk.Frame(b, bg=PANEL_CUERPO)
        tk.Frame(self.grp_perc, bg=PANEL_CUERPO, height=4).pack()
        self.s_sens = fila(Deslizador(self.grp_perc, t("perc.sens"), 0, 100, self.cfg["sensibilidad"],
                                      " %", self._cambio_rederivar))
        tk.Label(self.grp_perc, bg=PANEL_CUERPO, fg=TENUE, font=(FAM, 8), justify="left",
                 wraplength=252, anchor="w", text=t("perc.ayuda")).pack(fill="x", padx=10, pady=(2, 8))

        self.p_avanzado = Panel(cont, t("panel.avanzado"), abierto=False)
        b = self.p_avanzado.cuerpo
        tk.Label(b, text=t("av.intro"), bg=PANEL_CUERPO, fg=TENUE, font=(FAM, 8), justify="left",
                 anchor="w", wraplength=252).pack(fill="x", padx=10, pady=(8, 6))
        libre = t("av.sin_limite")
        self.s_onset = self._opcion_av(b, "av.seg", 5, 95, self.cfg["bp_onset"], escala=100, decimales=2)
        self.s_frame = self._opcion_av(b, "av.conf", 5, 95, self.cfg["bp_frame"], escala=100, decimales=2)
        self.s_fmin = self._opcion_av(
            b, "av.fmin", 0, FREQ_MAX_LIBRE, self.cfg["bp_fmin"],
            fmt=lambda v: libre if v < FREQ_MIN_LIBRE else f"{v} Hz")
        self.s_fmax = self._opcion_av(
            b, "av.fmax", 60, FREQ_MAX_LIBRE, self.cfg["bp_fmax"],
            fmt=lambda v: libre if v >= FREQ_MAX_LIBRE else f"{v} Hz")
        self.s_minlen = self._opcion_av(b, "av.minlen", 30, 1000, self.cfg["bp_minlen"], unidad=" ms")
        self.btn_av_aplicar = fila(Boton(b, t("av.aplicar"), self._aplicar_avanzado, color=AZUL,
                                         hover=AZUL_H), 3)
        self.btn_av_reset = fila(Boton(b, t("av.reset"), self._restablecer_avanzado), 3)
        tk.Frame(b, bg=PANEL_CUERPO, height=6).pack()

        self.p_exportar = Panel(cont, t("panel.exportar"))
        self.p_exportar.pack(fill="x", pady=(0, 5), padx=(0, 3))
        b = self.p_exportar.cuerpo
        f = tk.Frame(b, bg=PANEL_CUERPO)
        f.pack(fill="x", padx=10, pady=8)
        f.grid_columnconfigure((0, 1), weight=1, uniform="x")
        self.btn_mid = Boton(f, t("exp.midi"), self.guardar_midi)
        self.btn_mid.grid(row=0, column=0, sticky="ew", padx=(0, 2))
        self.btn_wav = Boton(f, t("exp.wav"), self.guardar_wav)
        self.btn_wav.grid(row=0, column=1, sticky="ew", padx=(2, 0))

        p = Panel(cont, t("panel.atajos"), abierto=False)
        p.pack(fill="x", padx=(0, 3), pady=(0, 5))
        tk.Label(p.cuerpo, bg=PANEL_CUERPO, fg=TENUE, font=(FAM, 8), justify="left", anchor="w",
                 wraplength=260, text=t("atajos.texto")).pack(fill="x", padx=10, pady=8)

    def _transporte(self):
        tr = tk.Frame(self, bg=CABECERA, height=44)
        tr.grid(row=2, column=0, sticky="ew", padx=3, pady=(2, 0))
        tr.pack_propagate(False)
        self.btn_grabar = Boton(tr, t("tr.grabar"), self.alternar_grabacion, bg=CABECERA, color=ROJO,
                                hover=ROJO_H, alto=30, ancho=120, fuente=FUENTE_B)
        self.btn_grabar.pack(side="left", padx=(10, 4), pady=7)
        self.btn_abrir = Boton(tr, t("tr.abrir"), self.abrir_audio, bg=CABECERA, alto=30, ancho=116)
        self.btn_abrir.pack(side="left", padx=4, pady=7)
        self.btn_play = Boton(tr, t("tr.escuchar"), self.alternar_reproduccion, bg=CABECERA, color=AZUL,
                              hover=AZUL_H, alto=30, ancho=124, fuente=FUENTE_B)
        self.btn_play.pack(side="right", padx=(4, 10), pady=7)
        self.nivel_barra = Barra(tr, TEAL, ancho=110)
        self.nivel_barra.pack(side="right", padx=(8, 4))
        tk.Label(tr, text=t("tr.nivel"), bg=CABECERA, fg=TENUE, font=FUENTE).pack(side="right")
        self.lbl_tiempo = tk.Label(tr, text="00:00", bg=CABECERA, fg=TEXTO, font=FUENTE, width=6)
        self.lbl_tiempo.pack(side="right", padx=(8, 0))
        self.barra = Barra(tr, ROJO)
        self.barra.pack(side="left", fill="x", expand=True, padx=14)
        if self.grabando:
            self.btn_grabar.poner_texto(t("tr.detener"))

    def _barra_estado(self):
        b = tk.Frame(self, bg=BARRA, height=24)
        b.grid(row=3, column=0, sticky="ew", pady=(2, 0))
        b.pack_propagate(False)
        self.lbl_estado = tk.Label(b, text="", bg=BARRA, fg=TENUE, font=FUENTE)
        self.lbl_estado.pack(side="left", padx=6)
        self.lbl_info = tk.Label(b, text=t("info.vacio"), bg=BARRA, fg=TENUE, font=FUENTE)
        self.lbl_info.pack(side="right", padx=12)
        self.estado(t("est.listo") if self.motor_listo else t("est.cargando"),
                    TEAL if self.motor_listo else None)

    def estado(self, texto, color=None):
        self._estado = (texto, color)
        self.lbl_estado.configure(text="  " + texto, fg=color or TENUE)

    def _rueda_global(self, e, d=None):
        try:
            w = self.winfo_containing(e.x_root, e.y_root)
        except Exception:
            return
        while w is not None:
            if w is self.desp:
                self.desp.rueda(d if d is not None else (1 if e.delta > 0 else -1))
                return
            w = w.master

    def _modo_perc(self):
        return self.tipos[self.seg_tipo.get()] == "percusion"

    def _mostrar_grupos(self):
        perc = self._modo_perc()
        self.grp_mel.pack_forget()
        self.grp_perc.pack_forget()
        (self.grp_perc if perc else self.grp_mel).pack(fill="x")
        self.p_sonido.poner_titulo(t("panel.percusion") if perc else t("panel.melodia"))
        if perc:
            self.p_avanzado.pack_forget()
        else:
            self.p_avanzado.pack(fill="x", pady=(0, 5), padx=(0, 3), before=self.p_exportar)

    def _habilitar(self):
        libre = not self.ocupado
        self.btn_grabar.habilitar(libre or self.grabando)
        self.btn_abrir.habilitar(libre)
        hay = self.cancion is not None and libre
        for b in (self.btn_play, self.btn_mid, self.btn_wav, self.btn_undo, self.btn_redo, self.btn_del):
            b.habilitar(hay)
        self.btn_bpm.habilitar(libre and bool(self.ruta_audio))
        self.btn_av_aplicar.habilitar(libre and bool(self.ruta_audio))

    def _opciones_bp(self):
        fmin, fmax = self.s_fmin.get(), self.s_fmax.get()
        return {"onset": self.s_onset.get() / 100.0, "frame": self.s_frame.get() / 100.0,
                "minlen": float(self.s_minlen.get()),
                "fmin": None if fmin < FREQ_MIN_LIBRE else float(fmin),
                "fmax": None if fmax >= FREQ_MAX_LIBRE else float(fmax)}

    def _leer(self):
        aj = motor.Ajustes(
            bpm=float(self.s_bpm.get()),
            tipo=self.tipos[self.seg_tipo.get()],
            ajustar=self.sw_ajustar.get(),
            timbre=self.instr[self.om_instr.get()],
            octava=int(self.seg_oct.get()),
            sensibilidad=self.s_sens.get(),
        )
        return {"aj": aj, "segundos": self.s_dur.get(), "solo_conteo": self.sw_conteo.get(),
                "mic": self.mic_map.get(self.om_mic.get()), "bp": self._opciones_bp()}

    def _cfg_actual(self):
        mic = self.om_mic.get()
        return {
            "bpm": self.s_bpm.get(), "duracion": self.s_dur.get(),
            "solo_conteo": self.sw_conteo.get(), "tipo": self.tipos[self.seg_tipo.get()],
            "instrumento": self.instr[self.om_instr.get()], "octava": self.seg_oct.get(),
            "ajustar": self.sw_ajustar.get(), "sensibilidad": self.s_sens.get(),
            "mic": "" if mic == t("in.mic_defecto") else mic, "rejilla": self.om_rejilla.get(),
            "idioma": i18n.codigo(),
            "bp_onset": self.s_onset.get(), "bp_frame": self.s_frame.get(),
            "bp_fmin": self.s_fmin.get(), "bp_fmax": self.s_fmax.get(),
            "bp_minlen": self.s_minlen.get(),
        }

    def _sincronizar_controles(self):
        if self.cancion is None:
            return
        aj = self.cancion.ajustes
        self.s_bpm.set(aj.bpm)
        self.seg_tipo.set(self._etiqueta(self.tipos, aj.tipo))
        self.sw_ajustar.set(aj.ajustar)
        self.s_sens.set(aj.sensibilidad)
        self._mostrar_grupos()

    def _info(self):
        c = self.cancion
        if c is None:
            self.lbl_info.configure(text=t("info.vacio"))
            return
        texto = t("info.fmt", tono=c.tonalidad, bpm=int(c.ajustes.bpm), compases=c.n_compases,
                  n=len(c.notas), unidad=t("info.golpes") if c.es_percusion else t("info.notas"))
        if c.editada:
            texto += t("info.editada")
        self.lbl_info.configure(text=texto, fg=TENUE)

    def mostrar_ayuda(self):
        Ventana(self, t("ayuda.titulo"), t("ayuda.texto"))

    def mostrar_creditos(self):
        items = "\n".join("•  " + x for x in i18n.lista("cred.items"))
        Ventana(self, t("cred.titulo"), t("cred.intro") + "\n" + items + "\n" + t("cred.nota"),
                ancho=640, alto=580)

    def mostrar_acerca(self):
        Ventana(self, t("acerca.titulo"), t("acerca.texto", **cargar_acerca()), ancho=520, alto=400)

    def cambiar_idioma(self, codigo):
        if codigo == i18n.codigo():
            return
        if self.ocupado or self.grabando:
            self.estado(t("idioma.ocupado"), "#ff6b6b")
            return
        self.detener_audio()
        self.cfg = self._cfg_actual()
        i18n.cargar(codigo)
        self.cfg["idioma"] = i18n.codigo()
        guardar_ajustes(self.cfg)
        self._reconstruir()

    def _reconstruir(self):
        Popup.cerrar()
        viejo = self.rollo
        for w in self.winfo_children():
            w.destroy()
        self.title(t("app.titulo"))
        self._construir()
        self._mostrar_grupos()
        self.rollo.copiar_estado(viejo)
        self.rollo.redibujar()
        self._info()
        self._habilitar()

    def _precargar(self):
        try:
            motor.precargar()
            self.cola.put(("estado", t("est.listo"), TEAL))
        except Exception as e:
            self.cola.put(("estado", t("est.error_bp"), ROJO))
            self.cola.put(("error", t("err.cargar_bp", e=e)))
        self.cola.put(("motor_listo",))

    def alternar_grabacion(self):
        if self.grabando:
            self.parar_evt.set()
            return
        if self.ocupado:
            return
        self.detener_audio()
        nombre = f"voz_{datetime.now():%Y%m%d_%H%M%S}.wav"
        try:
            CARPETA_GRAB.mkdir(exist_ok=True)
            ruta = CARPETA_GRAB / nombre
        except Exception:
            import tempfile
            ruta = Path(tempfile.gettempdir()) / nombre
        self.parar_evt = threading.Event()
        self.grabando = self.ocupado = True
        self.btn_grabar.poner_texto(t("tr.detener"))
        self._habilitar()
        threading.Thread(target=self._proceso, args=(ruta, self._leer(), True), daemon=True).start()

    def abrir_audio(self):
        if self.ocupado:
            return
        ruta = filedialog.askopenfilename(
            title=t("dlg.elegir_audio"),
            filetypes=[(t("dlg.tipo_audio"), "*.wav *.mp3 *.flac *.ogg *.m4a"),
                       (t("dlg.tipo_todos"), "*.*")])
        if not ruta:
            return
        if not self._confirmar_perdida():
            return
        self.detener_audio()
        self.ocupado = True
        self._habilitar()
        threading.Thread(target=self._proceso, args=(Path(ruta), self._leer(), False),
                         daemon=True).start()

    def _confirmar_perdida(self, clave="dlg.perder_audio"):
        if self.cancion is not None and self.cancion.editada:
            return messagebox.askyesno(t("app.titulo"), t(clave))
        return True

    def _proceso(self, ruta, p, grabar):
        try:
            if grabar:
                motor.grabar(ruta, p["segundos"], p["aj"].bpm, p["solo_conteo"], p["mic"],
                             self.parar_evt, nivel=self._set_nivel,
                             progreso=lambda *a: self.cola.put(("progreso",) + a))
                self.cola.put(("fin_grabacion",))
            self.cola.put(("estado", t("est.analizando"), AZUL_H))
            if p["aj"].tipo == "percusion":
                cruda = motor.transcribir_percusion(ruta)
            else:
                cruda = motor.transcribir(ruta, p["bp"])
            self.cola.put(("estado", t("est.generando"), AZUL_H))
            cancion = motor.crear_cancion(cruda, p["aj"])
            self.cola.put(("listo", cancion, cruda, str(ruta)))
        except Exception as e:
            self.cola.put(("fin_grabacion",))
            self.cola.put(("error", str(e)))

    def _set_nivel(self, v):
        self._nivel = max(self._nivel, v)

    def _cambio_rederivar(self, *_):
        if self.cruda is None:
            return
        if self._regen_id is not None:
            self.after_cancel(self._regen_id)
        self._regen_id = self.after(350, self._regenerar)

    def _cambio_tipo(self, v):
        self._mostrar_grupos()
        self._cambio_rederivar()

    def _cambio_timbre(self, v):
        if self.cancion is not None and not self.cancion.es_percusion:
            self.detener_audio()
            self.cancion.ajustes.timbre = self.instr[v]
            self._programar_render()

    def _cambio_octava(self, v):
        c = self.cancion
        if c is None or c.es_percusion:
            return
        delta = 12 * (int(v) - c.octava_aplicada)
        if delta == 0:
            return
        self.detener_audio()
        motor.cambiar_octava(c, int(v))
        self.rollo.transponer_historial(delta)
        self.rollo.ajustar_vertical()
        self.rollo.redibujar()
        self._programar_render()

    def _cambio_rejilla(self, v):
        self.rollo.div = REJILLAS[v]

    def _regenerar(self):
        self._regen_id = None
        if self.cruda is None or self.cancion is None:
            return
        if self.ocupado:
            self.pendiente = True
            return
        if self.cancion.editada and not messagebox.askyesno(t("app.titulo"), t("dlg.perder_ajuste")):
            self._sincronizar_controles()
            return
        self.detener_audio()
        self.ocupado = True
        self._habilitar()
        self.estado(t("est.actualizando"), AZUL_H)
        p = self._leer()
        cambia_tipo = p["aj"].tipo != self.cancion.ajustes.tipo

        def trabajo():
            try:
                if cambia_tipo:
                    self._proceso(Path(self.ruta_audio), p, False)
                    return
                self.cola.put(("listo", motor.crear_cancion(self.cruda, p["aj"]),
                               self.cruda, self.ruta_audio))
            except Exception as e:
                self.cola.put(("error", str(e)))

        threading.Thread(target=trabajo, daemon=True).start()

    def _aplicar_avanzado(self):
        if self.ocupado or not self.ruta_audio:
            return
        if not self._confirmar_perdida("dlg.perder_ajuste"):
            return
        self.detener_audio()
        self.ocupado = True
        self._habilitar()
        self.estado(t("est.analizando"), AZUL_H)
        threading.Thread(target=self._proceso, args=(Path(self.ruta_audio), self._leer(), False),
                         daemon=True).start()

    def _restablecer_avanzado(self):
        d = motor.BP_DEFECTO
        self.s_onset.set(round(d["onset"] * 100))
        self.s_frame.set(round(d["frame"] * 100))
        self.s_fmin.set(d["fmin"] if d["fmin"] is not None else 0)
        self.s_fmax.set(d["fmax"] if d["fmax"] is not None else FREQ_MAX_LIBRE)
        self.s_minlen.set(d["minlen"])

    def _detectar_bpm(self):
        if not self.ruta_audio or self.ocupado:
            return
        self.estado(t("est.detectando"), AZUL_H)
        ruta = self.ruta_audio

        def trabajo():
            try:
                self.cola.put(("bpm", motor.detectar_bpm(ruta)))
            except Exception as e:
                self.cola.put(("error", t("err.tempo", e=e)))

        threading.Thread(target=trabajo, daemon=True).start()

    def notas_cambiaron(self):
        c = self.cancion
        if c is None:
            return
        c.editada = True
        c.notas.sort(key=lambda n: (n.start, n.pitch))
        self.detener_audio()
        self._programar_render()
        self._info()

    def _programar_render(self):
        if self._render_id is not None:
            self.after_cancel(self._render_id)
        self._render_id = self.after(250, self._render_ahora)

    def _render_ahora(self):
        if self._render_id is not None:
            self.after_cancel(self._render_id)
            self._render_id = None
        if self.cancion is not None:
            motor.renderizar(self.cancion)

    def _poll(self):
        try:
            while True:
                msg = self.cola.get_nowait()
                tipo = msg[0]
                if tipo == "estado":
                    self.estado(msg[1], msg[2] if len(msg) > 2 else None)
                elif tipo == "motor_listo":
                    self.motor_listo = True
                elif tipo == "progreso":
                    tt, total, conteo = msg[1:4]
                    if tt < conteo:
                        self.estado(t("est.conteo"), AZUL_H)
                        self.lbl_tiempo.configure(text="00:00")
                    else:
                        self.estado(t("est.grab_perc") if self._modo_perc() else t("est.grab_melodia"),
                                    "#ff6b6b")
                        s = int(tt - conteo)
                        self.lbl_tiempo.configure(text=f"{s // 60:02d}:{s % 60:02d}")
                    self.barra.set(min(1.0, tt / total))
                elif tipo == "fin_grabacion":
                    self.grabando = False
                    self.btn_grabar.poner_texto(t("tr.grabar"))
                    self.barra.set(0)
                elif tipo == "listo":
                    self._aplicar_resultado(msg[1], msg[2], msg[3])
                elif tipo == "bpm":
                    self.s_bpm.set(msg[1])
                    self.estado(t("est.tempo_detectado", bpm=msg[1]), TEAL)
                    self._cambio_rederivar()
                elif tipo == "error":
                    if self.splash is not None:
                        self._cerrar_splash()
                    self.ocupado = False
                    self.grabando = False
                    self.btn_grabar.poner_texto(t("tr.grabar"))
                    self.estado(t("est.fallo"), "#ff6b6b")
                    self._habilitar()
                    messagebox.showerror(t("app.titulo"), msg[1])
        except queue.Empty:
            pass

        self._nivel_vis = max(self._nivel, self._nivel_vis * 0.85)
        self._nivel = 0.0
        self.nivel_barra.set(min(1.0, self._nivel_vis * 1.6))
        self.after(50, self._poll)

    def _aplicar_resultado(self, cancion, cruda, ruta):
        self.cancion, self.cruda, self.ruta_audio = cancion, cruda, ruta
        self.ocupado = False
        self.lbl_tiempo.configure(text="00:00")
        self.estado(t("est.midi_listo"), TEAL)
        self.rollo.nueva_cancion(cancion)
        self._info()
        self._habilitar()
        if self.pendiente:
            self.pendiente = False
            self._regenerar()

    def alternar_reproduccion(self):
        if self.reproduciendo:
            self.detener_audio()
            return
        if self.cancion is None or self.ocupado:
            return
        if self._render_id is not None:
            self._render_ahora()
        try:
            import sounddevice as sd
            sd.play(self.cancion.audio, sintetizador.SR)
        except Exception as e:
            messagebox.showerror(t("app.titulo"), t("err.reproducir", e=e))
            return
        self.reproduciendo = True
        self.t_play0 = time.monotonic()
        self.btn_play.poner_texto(t("tr.detener"))
        self._tick()

    def _tick(self):
        if not self.reproduciendo:
            return
        tt = time.monotonic() - self.t_play0
        if tt > len(self.cancion.audio) / sintetizador.SR:
            self.detener_audio()
            return
        self.rollo.mover_cabezal(tt)
        self.after(30, self._tick)

    def detener_audio(self):
        if self.reproduciendo:
            try:
                import sounddevice as sd
                sd.stop()
            except Exception:
                pass
        self.reproduciendo = False
        self.btn_play.poner_texto(t("tr.escuchar"))
        self.rollo.mover_cabezal(None)

    def _ruta_guardar(self, ext, nombre):
        try:
            CARPETA_SALIDA.mkdir(exist_ok=True)
            inicial = str(CARPETA_SALIDA)
        except Exception:
            inicial = str(Path.home())
        return filedialog.asksaveasfilename(
            defaultextension=ext, initialdir=inicial, initialfile=nombre,
            filetypes=[(ext.upper().strip("."), f"*{ext}")])

    def _nombre_base(self):
        return t("archivo.nombre_perc") if self.cancion.es_percusion else t("archivo.nombre_melodia")

    def guardar_midi(self):
        if self.cancion is None:
            return
        ruta = self._ruta_guardar(".mid", self._nombre_base() + ".mid")
        if ruta:
            try:
                self._render_ahora()
                self.cancion.midi.write(ruta)
                self.estado(t("est.midi_guardado"), TEAL)
            except Exception as e:
                messagebox.showerror(t("app.titulo"), str(e))

    def guardar_wav(self):
        if self.cancion is None:
            return
        ruta = self._ruta_guardar(".wav", self._nombre_base() + ".wav")
        if ruta:
            try:
                from scipy.io import wavfile
                self._render_ahora()
                wavfile.write(ruta, sintetizador.SR,
                              (np.clip(self.cancion.audio, -1, 1) * 32767).astype(np.int16))
                self.estado(t("est.wav_guardado"), TEAL)
            except Exception as e:
                messagebox.showerror(t("app.titulo"), str(e))

    def _cerrar(self):
        if self.cancion is not None and self.cancion.editada and not messagebox.askyesno(
                t("app.titulo"), t("dlg.salir")):
            return
        self.parar_evt.set()
        self.detener_audio()
        guardar_ajustes(self._cfg_actual())
        self.destroy()


if __name__ == "__main__":
    if sys.platform.startswith("win"):
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("DritBail.WavePitch")
        except Exception:
            pass
    App().mainloop()
