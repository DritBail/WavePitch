"""Sistema de idiomas de WavePitch.

Todos los textos de la interfaz viven en archivos JSON dentro de la carpeta
``idiomas/`` (uno por idioma: ``es.json``, ``en.json``...). El español (``es``)
es el idioma base y el respaldo: si a otro idioma le falta una clave, se usa el
texto en español.

Para añadir un idioma:
    1. Copia ``idiomas/es.json`` y renómbralo con el código del idioma (por ejemplo ``en.json``).
    2. Cambia ``"_nombre"`` por el nombre con el que debe aparecer en el menú.
    3. Traduce SOLO los valores. Las claves (a la izquierda de los dos puntos) no se tocan.
    4. Abre el programa: el idioma aparece solo en el selector de la barra superior.

Los valores pueden ser texto, o una lista de líneas (se unen con saltos de línea).
Se pueden usar marcadores como ``{bpm}``: no los traduzcas ni los quites.
"""
import json
import sys
from pathlib import Path

IDIOMA_BASE = "es"

_actual = {}
_base = {}
_codigo = IDIOMA_BASE


def _bases():
    cands = []
    if getattr(sys, "frozen", False):
        cands.append(Path(sys.executable).parent)
        if hasattr(sys, "_MEIPASS"):
            cands.append(Path(sys._MEIPASS))
    cands.append(Path(__file__).resolve().parent)
    return cands


def buscar(ruta_relativa):
    for base in _bases():
        p = base / ruta_relativa
        if p.exists():
            return p
    return None


def _leer_json(ruta):
    try:
        datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
        return datos if isinstance(datos, dict) else {}
    except Exception:
        return {}


def _leer_idioma(codigo):
    datos = {}
    for base in reversed(_bases()):
        archivo = base / "idiomas" / f"{codigo}.json"
        if archivo.is_file():
            datos.update(_leer_json(archivo))
    return datos


def disponibles():
    res = {}
    for base in reversed(_bases()):
        carpeta = base / "idiomas"
        if not carpeta.is_dir():
            continue
        for f in sorted(carpeta.glob("*.json")):
            if f.stem.startswith("_"):
                continue
            nombre = _leer_json(f).get("_nombre") or f.stem
            res[f.stem] = str(nombre)
    return res


def cargar(codigo):
    global _actual, _base, _codigo
    _base = _leer_idioma(IDIOMA_BASE)
    if codigo == IDIOMA_BASE:
        _actual, _codigo = {}, IDIOMA_BASE
        return _codigo
    datos = _leer_idioma(codigo)
    if datos:
        _actual, _codigo = datos, codigo
    else:
        _actual, _codigo = {}, IDIOMA_BASE
    return _codigo


def codigo():
    return _codigo


def nombre_actual():
    return disponibles().get(_codigo, _codigo)


def _valor(clave):
    if not _base:
        cargar(_codigo)
    return _actual.get(clave, _base.get(clave))


def t(clave, **datos):
    valor = _valor(clave)
    if valor is None:
        return clave
    if isinstance(valor, list):
        valor = "\n".join(str(x) for x in valor)
    valor = str(valor)
    if datos:
        try:
            return valor.format(**datos)
        except (KeyError, IndexError, ValueError):
            return valor
    return valor


def lista(clave):
    valor = _valor(clave)
    return list(valor) if isinstance(valor, list) else []
