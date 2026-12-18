# WavePitch

Canta una melodía (o marca un ritmo con la boca o las manos) y el programa la
convierte en notas MIDI. Antes de exportar puedes corregir errores en
un editor de notas básico. Exporta MIDI y WAV. El programa trae su propio
sintetizador, no necesitas soundfonts

## Archivos
- `app.py` – interfaz gráfica (tkinter puro) y editor de notas
- `motor.py` – grabación, Basic Pitch, detección de percusión y generación del MIDI
- `sintetizador.py` – genera el audio de previsualización (solo numpy)
- `i18n.py` – sistema de idiomas
- `idiomas/` – un archivo `.json` por idioma (`es.json` es el base)
- `acerca_de.json` – versión y datos de contacto de «Acerca de»
- `build_windows.bat` – compila el programa para Windows y crea un acceso directo

## Probarlo sin compilar
Necesitas Python 3.10 o 3.11 (Basic Pitch depende de librerías que aún no
soportan versiones más nuevas en todos los casos)

    python -m venv .venv
    .venv\Scripts\activate          (Linux/Mac: source .venv/bin/activate)
    pip install -r requirements.txt
    python app.py

En Linux necesitas además `libportaudio2` y `python3-tk`

## Compilar (portable)
Windows: doble clic en `build_windows.bat`. Hace dos cosas:

1. **Compila el programa:** `dist\WavePitch\WavePitch.exe`. Copia la carpeta COMPLETA
   `dist\WavePitch`; no se instala nada. Las grabaciones (`Grabaciones/`), las canciones
   (`Canciones/`) y tus preferencias (`ajustes.json`) se guardan junto al .exe, así que
   todo viaja contigo
2. **Crea `WavePitch.lnk`** en la misma carpeta que el `.bat`, sin preguntar, para abrir
   el programa con doble clic. Si mueves la carpeta del proyecto, vuelve a ejecutar el `.bat`

**La compilación tarda varios minutos y la carpeta final pesa 3 GB aproximadamente porque incluye**
**TensorFlow (lo usa Basic Pitch)**

## Sobre el antivirus
- Compila tú mismo con `--onedir --noupx` (ya está en el script). El modo
  `--onefile` y UPX son los que más falsos positivos provocan
- Si Windows Defender aún marca algo, añade la carpeta `dist` como exclusión o
  ejecuta el programa desde Python (`python app.py`), que no genera ningún .exe
- Un .exe sin firma digital siempre es más sospechoso para SmartScreen; es normal

## Uso
1. **Modo:** elige *Melodía* (cantas notas) o *Percusión* (beatbox, golpes en la
   mesa, palmadas). En percusión, los graves se asignan al bombo, los agudos al
   hi-hat y el resto a la caja; el ajuste *Sensibilidad* decide cuántos golpes
   suaves se detectan
2. **Tempo:** pon los BPM a los que vas a cantar (el metrónomo te guía)
3. **Grabar:** usa audífonos para que el clic no entre al micrófono (o activa
   "Metrónomo solo en el conteo"). En melodía, canta una nota a la vez
   También puedes **Abrir audio…** con una grabación y pulsar "Detectar tempo del audio"
4. **Edita** el resultado en el editor de notas (ver abajo)
5. **Escuchar** (o barra espaciadora) y **Guardar MIDI** / **Guardar WAV**

### Editor de notas
Seleccionar - Clic : Mayús+clic suma : arrastrar en vacío = caja 
Mover (tiempo y tono) - Arrastrar la nota. En percusión, arrastra a otro carril para cambiar de instrumento 
Cambiar duración - Arrastrar el borde derecho de la nota 
Añadir nota - Doble clic en un espacio vacío 
Borrar - Supr 
Tono / posición - ↑ ↓ (Mayús = octava) : ← → mueve un paso de cuadrícula 
Deshacer / Rehacer - Ctrl+Z / Ctrl+Y 
Zoom / desplazar - Rueda : Mayús+rueda : Ctrl+rueda : clic derecho o central y arrastrar 
Ajustar vista - Inicio 

El selector *Cuadrícula* (1/4, 1/8, 1/16) controla el ajuste magnético

**Qué se conserva al cambiar ajustes:** instrumento y octava mantienen tus
ediciones. Tempo, *Corregir notas a la escala*, sensibilidad y el cambio de modo
vuelven a generar las notas; si ya editaste algo, el programa te avisa antes

### Ajustes MIDI avanzados (solo modo Melodía)
Son las opciones de la demo de Basic Pitch. Arrancan en los valores que ya usaba
el programa, así que **no hace falta tocarlos**: el análisis es el mismo de siempre

Segmentación de notas - Qué tan fácil se parte una nota en dos (izquierda) o se une (derecha) 
Umbral de confianza - Confianza necesaria para crear una nota: izquierda = más notas, derecha = menos 
Tono mínimo / máximo - Rango de frecuencias permitido, en Hz. En el extremo no hay límite 
Longitud mínima de nota - Duración mínima, en milisegundos, para crear una nota 

Cambia lo que quieras y pulsa **Aplicar y volver a analizar** (necesita un audio
cargado). **Restablecer valores** vuelve a los originales. El tempo del archivo MIDI
ya se controla con el deslizador *Tempo*

## Idiomas
Los textos de la interfaz están en `idiomas/*.json`. El programa trae español e inglés
Para añadir un idioma:
1. Copia `idiomas/es.json` y renómbralo con el código del idioma (`en.json`, `pt.json`...)
2. Cambia `"_nombre"` por el nombre que verá el usuario en el selector
3. Traduce **solo los valores** (a la derecha de los dos puntos). No cambies las
   claves ni los marcadores como `{bpm}` o `{e}`
4. Abre el programa: el idioma aparece solo en el selector de la barra superior y se
   aplica al instante. Si falta alguna clave se muestra el texto en español
5. **Si realizas alguna traduccion, ¡Contactame para añadirla al repo!**

Los textos largos (ayuda, créditos, atajos) son listas de líneas: cada línea es un
párrafo, y las que empiezan con `# ` se muestran como título. Los nombres de las
notas (`notas.nombres`) también se traducen (Do, Re, Mi… o C, D, E…)
Si compilas el programa, la carpeta `idiomas` se copia junto al ejecutable: puedes
añadir idiomas **sin volver a compilar**

## Si algo falla al compilar
- Quita `--windowed` en el script para ver los errores en una consola
- "No module named ...": añade `--collect-all nombre_del_modulo` al comando
- Sin sonido al grabar o reproducir: revisa el micrófono/salida predeterminados
