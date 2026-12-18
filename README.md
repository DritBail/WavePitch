# WavePitch

Sing a melody (or tap a rhythm with your mouth or hands) and the program converts it into MIDI notes. Before exporting, you can fix mistakes in a basic note editor. Exports MIDI and WAV. The program includes its own synthesizer—no soundfonts needed

## Files
- `app.py` – graphical interface (pure tkinter) and note editor
- `motor.py` – recording, Basic Pitch, percussion detection, and MIDI generation
- `sintetizador.py` – generates preview audio (numpy only)
- `i18n.py` – language system
- `idiomas/` – one `.json` file per language (`es.json` is the base)
- `acerca_de.json` – version and contact info for "About"
- `build_windows.bat` – compiles the program for Windows and creates a shortcut

## Skipping compilation
You need Python 3.10 or 3.11 (Basic Pitch depends on libraries that do not yet support newer versions in all cases)

    python -m venv .venv
    .venv\Scripts\activate          (Linux/Mac: source .venv/bin/activate)
    pip install -r requirements.txt
    python app.py

On Linux, you also need `libportaudio2` and `python3-tk`

## Compiling (portable)
Windows: double-click `build_windows.bat`. It does two things:

1. **Compiles the program:** `dist\WavePitch\WavePitch.exe`. Copy the ENTIRE `dist\WavePitch` folder; nothing is installed. Recordings (`Grabaciones/`), songs (`Canciones/`), and your preferences (`ajustes.json`) are saved next to the .exe, so everything travels with you
2. **Creates `WavePitch.lnk`** in the same folder as the `.bat` file, without asking, so you can open the program with a double-click. If you move the project folder, run the `.bat` again

**Compilation takes several minutes and the final folder weighs around 3 GB because it includes TensorFlow (used by Basic Pitch).**

## About antivirus software
- Compile it yourself with `--onedir --noupx` (already set in the script). `--onefile` mode and UPX are the main causes of false positives.
- If Windows Defender still flags something, add the `dist` folder as an exclusion or run the program directly from Python (`python app.py`), which doesn't generate an .exe.
- An unsigned .exe is always more suspicious to SmartScreen; this is normal

## Usage
1. **Mode:** choose *Melody* (you sing notes) or *Percussion* (beatbox, tapping on a table, clapping). In percussion mode, low frequencies are assigned to the kick, highs to the hi-hat, and the rest to the snare; the *Sensitivity* setting controls how many soft hits are detected
2. **Tempo:** set the BPM you'll be singing at (the metronome guides you)
3. **Record:** use headphones so the click doesn't bleed into the mic (or enable "Metronome only during count-in"). In melody mode, sing one note at a time
   You can also click **Open audio…** with a recording and press "Detect audio tempo"
4. **Edit** the result in the note editor (see below)
5. **Play** (or press the spacebar) and **Save MIDI** / **Save WAV**

### Note editor
Select - Click : Shift+click adds : drag on empty space = box select  
Move (time and pitch) - Drag the note. In percussion mode, drag to another lane to change the instrument  
Change duration - Drag the right edge of the note  
Add note - Double-click on an empty space  
Delete - Del  
Pitch / position - ↑ ↓ (Shift = octave) : ← → moves one grid step  
Undo / Redo - Ctrl+Z / Ctrl+Y  
Zoom / scroll - Wheel : Shift+wheel : Ctrl+wheel : right or middle click and drag  
Fit view - Home  

The *Grid* selector (1/4, 1/8, 1/16) controls magnetic snapping

**What is preserved when changing settings:** instrument and octave keep your edits. Tempo, *Snap notes to scale*, sensitivity, and switching modes regenerate the notes; if you've already made edits, the program will warn you first

### Advanced MIDI settings (Melody mode only)
These are the options from the Basic Pitch demo. They start at the default values the program already used, so **you don't need to touch them**—the analysis works the same as always

Note segmentation - How easily a note is split in two (left) or merged (right)  
Confidence threshold - Confidence required to create a note: left = more notes, right = fewer  
Minimum / maximum pitch - Allowed frequency range, in Hz. At the far end, there is no limit  
Minimum note length - Minimum duration, in milliseconds, to create a note  

Change whatever you like and press **Apply and re-analyze** (requires a loaded audio file). **Reset defaults** restores the original values. The MIDI file tempo is already controlled by the *Tempo* slider

## Languages
The interface texts are located in `idiomas/*.json`. The program includes Spanish and English
To add a language:
1. Copy `idiomas/es.json` and rename it with the language code (`en.json`, `pt.json`, etc.)
2. Change `"_nombre"` to the name the user will see in the selector
3. Translate **only the values** (to the right of the colon). Do not change the keys or placeholders like `{bpm}` or `{e}`
4. Open the program: the language automatically appears in the top bar selector and applies immediately. If any key is missing, the Spanish text is shown
5. **If you make a translation, contact me to add it to the repo!**

Long texts (help, credits, shortcuts) are lists of lines: each line is a paragraph, and lines starting with `# ` are displayed as headings. Note names (`notas.nombres`) are also translated (Do, Re, Mi… or C, D, E…)
If you compile the program, the `idiomas` folder is copied next to the executable: you can add languages **without recompiling**

## If something fails when compiling
- Remove `--windowed` from the script to see errors in a console window
- "No module named ...": add `--collect-all module_name` to the command
- No sound when recording or playing back: check your default microphone/output devices