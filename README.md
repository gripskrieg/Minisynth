# MiniSynth

A software synthesizer built with Python, featuring a modern dark-themed UI.

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![License](https://img.shields.io/badge/License-MIT-green)

---

## Features

| Section | Controls |
|---|---|
| **VCO** | Detune (±50 cents), Volume |
| **Waveform** | Rotary selector — Sine, Square, Sawtooth |
| **LFO** | Rate (0.1–20 Hz), Depth |
| **Filter** | Low-pass / High-pass / Off toggle, Cutoff frequency knob |
| **Reverb** | Vertical slider (0–100%) |
| **OSC 2** | Second oscillator with waveform selector and mix knob |
| **ADSR** | Full Attack, Decay, Sustain, Release envelope |
| **Chorus** | Detuned oscillator copy with mix control |
| **Drive** | Tanh waveshaping distortion/overdrive |
| **Delay** | Echo with time and feedback knobs |
| **Polyphony** | Up to 16 simultaneous voices |
| **Arpeggiator** | BPM rate, UP / DOWN / UP-DN / RND patterns |
| **Pitch Bend** | On-screen spring-return strip + MIDI pitch wheel |
| **Octave Shift** | ±2 octave transpose buttons |
| **Presets** | 7 built-in presets + save/load/delete user presets |
| **MIDI Learn** | Right-click any knob, move a CC to bind it |
| **MIDI In** | Device selector, activity LED, velocity-sensitive, sustain pedal (CC 64) |
| **Keyboard** | 2-octave clickable piano (C4–B5) |

---

## Requirements

- Python 3.10 or later
- macOS, Windows, or Linux with a working audio device

### Python packages

```
numpy
scipy
pygame
python-rtmidi
mido
```

> **Note — macOS / Linux:** `tkinter` ships with the standard Python installer from [python.org](https://python.org). If you installed Python via Homebrew you may need to run `brew install python-tk` separately.

> **Note — Linux (MIDI):** `python-rtmidi` compiles a C extension and requires ALSA/JACK headers before `pip install`:
> ```bash
> sudo apt install libasound2-dev libjack-jackd2-dev
> ```
> On macOS and Windows, pre-built wheels are downloaded automatically — no compiler needed.

---

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/your-username/minisynth.git
cd minisynth
```

### 2. Create and activate a virtual environment (recommended)

```bash
# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate

# Windows
python -m venv .venv
.venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

---

## Running MiniSynth

```bash
python minisynth.py
```

The synthesizer window will open immediately. No additional configuration is needed.

---

## How to use

### Waveform selector
Drag the large rotary dial **left or right** to cycle through waveforms:
- **Sine** — smooth, pure tone
- **Square** — bright, buzzy character
- **Sawtooth** — rich, harmonically dense

### VCO (Voltage-Controlled Oscillator)
Drag the knobs **up to increase, down to decrease**:
- **Detune** — shifts the pitch by up to ±50 cents for chorus/detuning effects
- **Volume** — master output level

### LFO (Low-Frequency Oscillator)
Modulates the amplitude of the output signal:
- **Rate** — how fast the LFO oscillates (0.1–20 Hz)
- **Depth** — how strongly it modulates the signal (0 = off)

### Filter
- Click **LP** for a low-pass filter (cuts high frequencies)
- Click **HP** for a high-pass filter (cuts low frequencies)
- Click **OFF** to bypass the filter
- **Cutoff** knob sets the filter frequency (20 Hz – 20 kHz)

### Reverb
Drag the **vertical slider** up to add reverb to the output. The percentage is shown below the slider.

### OSC 2 and oscillator mix
A second oscillator runs at the same pitch but with an independently selectable waveform. Drag the **MIX** knob to blend from OSC 1 (left) to OSC 2 (right).

### ADSR envelope
Four knobs shape the volume envelope of every note:
- **ATK** — time to reach full volume after key press (0.001–2 s)
- **DCY** — time to fall to the sustain level (0.001–2 s)
- **SUS** — level held while the key is down (0–1)
- **REL** — fade time after key release (0.001–3 s)

### Chorus
Adds a detuned copy of the oscillator with a 13 ms offset for a thickening effect:
- **DETUNE** — how many cents the copy is shifted (0–50)
- **MIX** — how much chorus is blended in (0–1)

### Drive
Applies tanh waveshaping before the filter for overdrive and distortion. Values above ~3 produce obvious saturation.

### Delay
Adds echoes to the sound:
- **TIME** — echo repeat interval (0.01–1 s)
- **FEEDBACK** — how much each echo feeds back into itself (0–0.9)

### Pitch bend
The vertical strip to the left of the keyboard. Drag up for sharper pitch, down for flatter. Releases spring back to centre (±2 semitones). MIDI pitch wheel is also supported.

### Octave shift
The **◄** and **►** buttons transpose the entire keyboard by ±2 octaves.

### Arpeggiator
Cycles through held notes automatically:
1. Click **OFF** to toggle the arpeggiator on (turns red).
2. Hold one or more keys (or MIDI notes).
3. Set **BPM** for the step rate and choose a pattern:
   - **UP** — lowest to highest
   - **DOWN** — highest to lowest
   - **UP-DN** — bounce up and down
   - **RND** — random order

### Presets
Select a preset from the dropdown to load it instantly. All knobs update to match. To save your own:
1. Dial in your sound.
2. Click **SAVE** and enter a name.
3. Your preset appears in the list and is stored in `~/.minisynth_presets.json`.

Click **DEL** to remove the currently selected user preset (built-in presets cannot be deleted).

### MIDI learn
Bind any hardware CC knob to any synth parameter:
1. Click **LEARN** in the MIDI bar (button turns orange).
2. Right-click the on-screen knob you want to control.
3. Move the CC on your hardware controller — the binding is made instantly.

### Keyboard
Click any key on the 2-octave piano keyboard to play a note. The key highlights red while held. Release the mouse button to stop the note.

### MIDI input
The **MIDI IN** bar sits between the controls and the keyboard.

1. Plug in your MIDI controller before launching (or click **Refresh** after plugging in).
2. Select your device from the dropdown — the status label confirms the connection.
3. The red LED flashes on every incoming MIDI message.

MIDI notes outside the two-octave keyboard range (C4–B5) still play audio; only notes within that range highlight on the on-screen keyboard.

**Velocity sensitivity** — how hard you press a key scales the output volume for that note.

**CC (Continuous Controller) mapping:**

| CC# | Standard name | Controls | Scaling |
|-----|---|---|---|
| 1 | Mod wheel | LFO Depth | Linear |
| 3 | (free encoder) | LFO Rate | Linear |
| 7 | Channel Volume | Volume | Linear |
| 74 | Brightness | Filter Cutoff | Logarithmic |
| 91 | Reverb Send | Reverb Amount | Linear |

The on-screen knobs and sliders update in real time as CC messages arrive.

---

## Project structure

```
minisynth/
├── minisynth.py      # Full application (single file)
├── requirements.txt  # Python dependencies
├── LICENSE           # MIT License
└── README.md         # This file
```

---

## Troubleshooting

**No sound on macOS**
> System Preferences → Sound → Output — make sure a device is selected. If using a virtual environment, ensure pygame installed correctly with `python -c "import pygame; print(pygame.__version__)"`.

**`ModuleNotFoundError: No module named 'tkinter'`**
> Install the Tk bindings for your Python version. On Homebrew Python: `brew install python-tk`. On Ubuntu/Debian: `sudo apt install python3-tk`.

**Audio crackles or dropouts**
> Close other audio applications. You can also try increasing the buffer size by editing `BUFFER_SIZE = 512` in `minisynth.py` to a larger power of two (e.g. `1024`).

**No MIDI devices shown**
> Click **Refresh** after plugging in the controller. On Linux, verify the device is visible with `aconnect -l` and that your user is in the `audio` group (`sudo usermod -aG audio $USER`, then log out and back in).

**MIDI works but no sound**
> Confirm the MIDI channel matches (MiniSynth responds to all channels). Check that velocity is above zero — some controllers default to sending velocity 0 for light presses.

---

## Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/my-feature`
3. Commit your changes: `git commit -m "Add my feature"`
4. Push to your fork: `git push origin feature/my-feature`
5. Open a Pull Request

Please keep changes focused — one feature or fix per PR.

---

## License

This project is licensed under the [MIT License](LICENSE).
