"""Convierte un objeto pretty_midi en audio sin necesitar soundfonts ni FluidSynth,
lo que mantiene el programa portable y fácil de compilar"""
import numpy as np

SR = 44100

# h = amplitudes de los armónicos, a/d/s/r = envolvente (seg), vib = profundidad
# del vibrato, caida = decaimiento exponencial (para sonidos de ataque percusivo)
TIMBRES = {
    "suave":        dict(h=[1, .25, .08],                   a=.04,  d=.12, s=.80, r=.15, vib=.004, caida=0),
    "piano":        dict(h=[1, .55, .35, .22, .12, .06],    a=.004, d=.20, s=.40, r=.25, vib=0,    caida=2.2),
    "sintetizador": dict(h=[1, .5, .33, .25, .2, .16, .12], a=.01,  d=.15, s=.65, r=.12, vib=0,    caida=0),
    "cuerdas":      dict(h=[1, .6, .45, .3, .18, .1],       a=.18,  d=.25, s=.85, r=.35, vib=.003, caida=0),
    "guitarra":     dict(h=[1, .7, .5, .3, .2, .1, .05],    a=.003, d=.15, s=.30, r=.12, vib=0,    caida=3.5),
    "bajo":         dict(h=[1, .4, .15],                    a=.01,  d=.15, s=.75, r=.10, vib=0,    caida=.8),
}

GANANCIA = {"Melodia": 0.55, "Percusion": 0.80}


def _envolvente(dur, r, a, d, s, sr):
    n = int((dur + r) * sr)
    t = np.arange(n) / sr
    a_ = min(a, dur * 0.4)
    d_ = min(d, dur * 0.5)
    tiempos = [0, a_, a_ + d_, dur + 1e-4, dur + r + 2e-4]
    valores = [0, 1, s, s, 0]
    return t, np.interp(t, tiempos, valores)


def _nota(pitch, dur, vel, cfg, sr):
    dur = max(dur, 0.05)
    f = 440.0 * 2 ** ((pitch - 69) / 12)
    t, env = _envolvente(dur, cfg["r"], cfg["a"], cfg["d"], cfg["s"], sr)
    if cfg["vib"]:
        w = 2 * np.pi * 5.5
        fase = 2 * np.pi * f * (t - cfg["vib"] / w * np.cos(w * t))
    else:
        fase = 2 * np.pi * f * t
    onda = np.zeros_like(t)
    total = 0.0
    for k, amp in enumerate(cfg["h"], start=1):
        if k * f >= sr / 2:
            break
        onda += amp * np.sin(k * fase)
        total += amp
    onda /= max(total, 1e-9)
    if cfg["caida"]:
        env = env * np.exp(-cfg["caida"] * t)
    return (onda * env * (vel / 127.0)).astype(np.float32)


def _bombo(sr):
    t = np.arange(int(0.35 * sr)) / sr
    f = 45 + 110 * np.exp(-t * 25)
    fase = 2 * np.pi * np.cumsum(f) / sr
    return (np.sin(fase) * np.exp(-t * 9)).astype(np.float32)


def _caja(sr, rng):
    t = np.arange(int(0.22 * sr)) / sr
    ruido = rng.standard_normal(len(t)) * np.exp(-t * 22)
    tono = np.sin(2 * np.pi * 190 * t) * np.exp(-t * 28)
    return (0.35 * ruido + 0.5 * tono).astype(np.float32)


def _hihat(sr, rng):
    t = np.arange(int(0.06 * sr)) / sr
    ruido = np.diff(rng.standard_normal(len(t) + 1))
    return (0.2 * ruido * np.exp(-t * 70)).astype(np.float32)


def _mezclar(out, onda, t, sr):
    i = int(t * sr)
    if i >= len(out):
        return
    j = min(i + len(onda), len(out))
    out[i:j] += onda[: j - i]


def renderizar(midi, timbres, sr=SR):
    rng = np.random.default_rng(1)
    percusion = {36: _bombo(sr), 38: _caja(sr, rng), 42: _hihat(sr, rng)}
    out = np.zeros(int((midi.get_end_time() + 1.5) * sr), dtype=np.float32)

    for inst in midi.instruments:
        g = GANANCIA.get(inst.name, 0.4)
        cfg = None if inst.is_drum else TIMBRES[timbres.get(inst.name, "suave")]
        for n in inst.notes:
            if inst.is_drum:
                base = percusion.get(n.pitch)
                if base is None:
                    continue
                onda = base * (n.velocity / 127.0)
            else:
                onda = _nota(n.pitch, n.end - n.start, n.velocity, cfg, sr)
            _mezclar(out, onda * g, n.start, sr)

    pico = float(np.max(np.abs(out))) if len(out) else 0.0
    if pico > 0:
        out = np.tanh(out / pico * 1.4) / np.tanh(1.4) * 0.9
    return out.astype(np.float32)
