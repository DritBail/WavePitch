import math
import threading
import time
from dataclasses import dataclass
import numpy as np
import pretty_midi
import sintetizador
from i18n import lista, t
#todo esta escrito en español por flojera
ESCALAS = {
    "mayor": [0, 2, 4, 5, 7, 9, 11],
    "menor": [0, 2, 3, 5, 7, 8, 10],
}
NOMBRES = ["Do", "Do#", "Re", "Re#", "Mi", "Fa", "Fa#", "Sol", "Sol#", "La", "La#", "Si"]
PROGRAMAS = {"suave": 73, "piano": 0, "sintetizador": 80, "cuerdas": 48, "guitarra": 24}
#nota MIDI > nombre (español)
PERCUSION = {42: "Hi-hat", 38: "Caja", 36: "Bombo"}
BP_DEFECTO = {"onset": 0.6, "frame": 0.4, "minlen": 120, "fmin": 80, "fmax": 1100}


def nombre_nota(pc):
    """Nombre de una nota (0-11) en el idioma activo (Do, Re, Mi... / C, D, E...)."""
    nombres = lista("notas.nombres")
    return nombres[pc % 12] if len(nombres) == 12 else NOMBRES[pc % 12]


def nombre_percusion(nota):
    return t(f"perc.nombre.{nota}")


@dataclass
class Ajustes:
    bpm: float = 100.0
    tipo: str = "melodia"
    ajustar: bool = True
    timbre: str = "suave"
    octava: int = 0
    sensibilidad: int = 60


@dataclass
class Golpe:
    t: float
    fuerza: float
    bajo: float
    alto: float
    centro: float
    pico: float


class Cancion:
    def __init__(self, ajustes, notas, raiz=0, escala="mayor"):
        self.ajustes = ajustes
        self.notas = notas
        self.raiz = raiz
        self.escala = escala
        self.octava_aplicada = ajustes.octava
        self.editada = False
        self.midi = None
        self.audio = None

    @property
    def es_percusion(self):
        return self.ajustes.tipo == "percusion"

    @property
    def tonalidad(self):
        if self.es_percusion:
            return t("modo.percusion")
        return t("ton.fmt", nota=nombre_nota(self.raiz), escala=t(f"escala.{self.escala}"))

    @property
    def comp(self):
        return 4 * 60.0 / self.ajustes.bpm

    @property
    def n_compases(self):
        fin = max((n.end for n in self.notas), default=0.0)
        return max(1, math.ceil(fin / self.comp - 1e-6))

    @property
    def duracion(self):
        return self.n_compases * self.comp


def listar_microfonos():
    try:
        import sounddevice as sd
        api = sd.query_devices(kind="input").get("hostapi")
        res = []
        for i, d in enumerate(sd.query_devices()):
            if d["max_input_channels"] > 0 and (api is None or d["hostapi"] == api):
                res.append((i, d["name"]))
        return res
    except Exception:
        return []


def grabar(ruta, segundos, bpm, solo_conteo, dispositivo, parar, nivel, progreso, sr=22050):
    import sounddevice as sd
    from scipy.io import wavfile

    beat = 60.0 / bpm
    conteo = 4
    n_conteo = int(conteo * beat * sr)
    total = n_conteo + int(segundos * sr)

    click = np.zeros(total, dtype=np.float32)
    dur = int(0.03 * sr)
    tt = np.arange(dur) / sr
    for i in range(int(total / sr / beat) + 1):
        if solo_conteo and i >= conteo:
            break
        ini = int(i * beat * sr)
        if ini + dur > total:
            break
        frec = 1600 if i % 4 == 0 else 1000
        click[ini:ini + dur] = (0.35 * np.sin(2 * np.pi * frec * tt) * np.exp(-tt * 80)).astype(np.float32)

    buf = np.zeros(total, dtype=np.float32)
    estado = {"pos": 0}
    fin = threading.Event()

    def callback(indata, outdata, frames, tiempo, status):
        i = estado["pos"]
        n = max(0, min(frames, total - i))
        outdata.fill(0)
        if n:
            outdata[:n, 0] = click[i:i + n]
            buf[i:i + n] = indata[:n, 0]
            nivel(float(np.max(np.abs(indata[:n, 0]))))
        estado["pos"] = i + n
        if n < frames or parar.is_set():
            raise sd.CallbackStop

    def _indice(kind):
        try:
            return sd.query_devices(kind=kind)["index"]
        except Exception:
            return None

    din = dispositivo if dispositivo is not None else _indice("input")
    dout = _indice("output")
    kwargs = {}
    if din is not None and dout is not None:
        kwargs["device"] = (din, dout)

    limite = time.monotonic() + total / sr + 5
    with sd.Stream(samplerate=sr, channels=1, dtype="float32",
                   callback=callback, finished_callback=fin.set, **kwargs):
        while not fin.wait(0.05):
            progreso(estado["pos"] / sr, total / sr, n_conteo / sr)
            if time.monotonic() > limite:
                break

    audio = buf[n_conteo:estado["pos"]]
    if len(audio) < sr:
        raise ValueError(t("err.grab_corta"))
    pico = float(np.max(np.abs(audio)))
    if pico < 0.002:
        raise ValueError(t("err.sin_sonido"))
    audio = audio / pico * 0.9
    wavfile.write(str(ruta), sr, (audio * 32767).astype(np.int16))


def detectar_bpm(ruta):
    import librosa
    y, sr = librosa.load(str(ruta), sr=22050, mono=True)
    try:
        from librosa.feature.rhythm import tempo as _tempo
    except ImportError:
        _tempo = librosa.beat.tempo
    t = float(np.atleast_1d(_tempo(y=y, sr=sr))[0])
    while t < 70:
        t *= 2
    while t > 160:
        t /= 2
    return int(round(t))


def precargar():
    from basic_pitch.inference import predict  # noqa: F401


def transcribir(ruta_audio, bp=None):
    from basic_pitch.inference import predict

    o = dict(BP_DEFECTO)
    o.update(bp or {})
    if o["fmin"] is not None and o["fmax"] is not None and o["fmin"] >= o["fmax"]:
        raise ValueError(t("err.rango_tono"))
    _, midi, _ = predict(
        str(ruta_audio),
        onset_threshold=o["onset"],
        frame_threshold=o["frame"],
        minimum_note_length=o["minlen"],
        minimum_frequency=o["fmin"],
        maximum_frequency=o["fmax"],
    )
    melodia = extraer_melodia(midi)
    if not melodia:
        raise ValueError(t("err.sin_notas"))
    return melodia


def extraer_melodia(midi):
    todas = sorted((n for inst in midi.instruments for n in inst.notes),
                 key=lambda n: (n.start, -n.velocity))
    mono = []
    for n in todas:
        nueva = pretty_midi.Note(velocity=n.velocity, pitch=n.pitch, start=n.start, end=n.end)
        while mono and nueva.start < mono[-1].end:
            mono[-1].end = nueva.start
            if mono[-1].end - mono[-1].start < 0.06:
                mono.pop()
            else:
                break
        mono.append(nueva)
    return mono


def cuantizar(notas, bpm, paso=0.25):
    seg = 60.0 / bpm * paso
    res = []
    for n in notas:
        ini = round(n.start / seg) * seg
        fin = max(round(n.end / seg) * seg, ini + seg)
        res.append(pretty_midi.Note(velocity=n.velocity, pitch=n.pitch, start=ini, end=fin))
    res.sort(key=lambda n: n.start)
    for a, b in zip(res, res[1:]):
        if a.end > b.start:
            a.end = b.start
    return [n for n in res if n.end - n.start > 1e-6]


def detectar_tonalidad(notas):
    mejor = None
    for modo, esc in ESCALAS.items():
        for raiz in range(12):
            pcs = {(raiz + i) % 12 for i in esc}
            puntos = 0.0
            for n in notas:
                d = n.end - n.start
                pc = n.pitch % 12
                puntos += d if pc in pcs else -d
                if pc == raiz:
                    puntos += 0.3 * d
                if pc == (raiz + 7) % 12:
                    puntos += 0.15 * d
            if mejor is None or puntos > mejor[0]:
                mejor = (puntos, raiz, modo)
    return mejor[1], mejor[2]


def ajustar_a_escala(notas, raiz, modo):
    pcs = {(raiz + i) % 12 for i in ESCALAS[modo]}
    for n in notas:
        for delta in (0, -1, 1, -2, 2):
            if (n.pitch + delta) % 12 in pcs:
                n.pitch += delta
                break

#recomiendo hacer beatbox pero no lo he probado ni puta idea
def transcribir_percusion(ruta_audio):
    import librosa
    sr, hop, ventana = 22050, 256, 2048
    y, _ = librosa.load(str(ruta_audio), sr=sr, mono=True)
    if len(y) < sr // 4:
        raise ValueError(t("err.audio_corto"))
    env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
    picos = librosa.onset.onset_detect(
        onset_envelope=env, sr=sr, hop_length=hop, delta=0.03,
        wait=max(1, int(0.05 * sr / hop)), backtrack=False)
    if len(picos) == 0:
        raise ValueError(t("err.sin_golpes"))
    inicios = librosa.onset.onset_backtrack(picos, env)
    tiempos = librosa.frames_to_time(inicios, sr=sr, hop_length=hop)
    fmax = float(env.max()) + 1e-9
    freqs = np.fft.rfftfreq(ventana, 1.0 / sr)
    hann = np.hanning(ventana)
    golpes = []
    for pico, t in zip(picos, tiempos):
        i = int(t * sr)
        seg = y[i:i + ventana]
        if len(seg) < ventana:
            seg = np.pad(seg, (0, ventana - len(seg)))
        p = np.abs(np.fft.rfft(seg * hann)) ** 2
        total = float(p.sum()) + 1e-12
        golpes.append(Golpe(
            t=float(t),
            fuerza=float(env[pico]) / fmax,
            bajo=float(p[freqs < 250].sum()) / total,
            alto=float(p[freqs > 3500].sum()) / total,
            centro=float((freqs * p).sum()) / total,
            pico=float(np.max(np.abs(seg))),
        ))
    return golpes


def clasificar_golpe(g):
    if g.bajo > 0.50:
        return 36
    if g.alto > 0.55 or g.centro > 5500:
        return 42
    return 38


def golpes_a_notas(golpes, aj):
    pico_global = max(g.pico for g in golpes) + 1e-9
    minimo = 0.03 + (100 - aj.sensibilidad) / 100.0 * 0.37
    usados = [g for g in golpes if g.pico >= minimo * pico_global and g.fuerza >= 0.03]
    if not usados:
        raise ValueError(t("err.sin_umbral"))
    pmax = max(g.pico for g in usados) + 1e-9
    seg = 60.0 / aj.bpm * 0.25
    notas = {}
    for g in usados:
        k = (max(0, int(round(g.t / seg))), clasificar_golpe(g))
        vel = int(55 + 65 * (g.pico / pmax) ** 0.7)
        if k not in notas or vel > notas[k].velocity:
            notas[k] = pretty_midi.Note(velocity=vel, pitch=k[1],
                                        start=k[0] * seg, end=k[0] * seg + seg)
    return sorted(notas.values(), key=lambda n: (n.start, n.pitch))


def crear_cancion(cruda, aj):
    if aj.tipo == "percusion":
        cancion = Cancion(aj, golpes_a_notas(cruda, aj))
    else:
        notas = cuantizar(cruda, aj.bpm)
        if not notas:
            raise ValueError(t("err.sin_cuant"))
        raiz, escala = detectar_tonalidad(notas)
        if aj.ajustar:
            ajustar_a_escala(notas, raiz, escala)
        for n in notas:
            n.pitch = int(min(127, max(0, n.pitch + 12 * aj.octava)))
            n.velocity = int(np.clip(n.velocity, 70, 110))
        cancion = Cancion(aj, notas, raiz, escala)
    renderizar(cancion)
    return cancion


def cambiar_octava(cancion, octava):
    delta = 12 * (octava - cancion.octava_aplicada)
    for n in cancion.notas:
        n.pitch = int(min(127, max(0, n.pitch + delta)))
    cancion.octava_aplicada = octava
    cancion.ajustes.octava = octava


def construir_midi(cancion):
    aj = cancion.ajustes
    midi = pretty_midi.PrettyMIDI(initial_tempo=aj.bpm)
    if cancion.es_percusion:
        inst = pretty_midi.Instrument(program=0, is_drum=True, name="Percusion")
    else:
        inst = pretty_midi.Instrument(program=PROGRAMAS[aj.timbre], name="Melodia")
    for n in sorted(cancion.notas, key=lambda n: (n.start, n.pitch)):
        inst.notes.append(pretty_midi.Note(
            int(np.clip(n.velocity, 1, 127)), int(n.pitch), float(n.start), float(n.end)))
    midi.instruments.append(inst)
    return midi


def renderizar(cancion):
    cancion.midi = construir_midi(cancion)
    cancion.audio = sintetizador.renderizar(cancion.midi, {"Melodia": cancion.ajustes.timbre})
