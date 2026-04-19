#!/usr/bin/env python3
"""MiniSynth — Python software synthesizer, fully-featured edition."""

import tkinter as tk
from tkinter import ttk, simpledialog, messagebox
import numpy as np
import pygame
import pygame.mixer
import queue
import math
import json
import os
import random
from collections import OrderedDict

try:
    import mido
    MIDI_AVAILABLE = True
except ImportError:
    MIDI_AVAILABLE = False

# ── Audio constants ──────────────────────────────────────────────────────────
SAMPLE_RATE = 44100
BUFFER_SIZE = 512
MAX_VOICES  = 16

pygame.mixer.pre_init(SAMPLE_RATE, -16, 1, BUFFER_SIZE)
pygame.mixer.init()
pygame.mixer.set_num_channels(MAX_VOICES)

# ── Colour palette ───────────────────────────────────────────────────────────
BG        = "#1a1a2e"
PANEL     = "#16213e"
ACCENT    = "#0f3460"
KNOB_BG   = "#0d2137"
KNOB_RIM  = "#e94560"
TEXT      = "#e0e0e0"
DIMTEXT   = "#7a8ba0"
WHITE_KEY = "#dce8f0"
BLACK_KEY = "#1a1a2e"
KEY_PRESS = "#e94560"
LEARN_COL = "#f5a623"

# ── MIDI helpers ─────────────────────────────────────────────────────────────
_MIDI_NOTE_NAMES = ['C','C#','D','D#','E','F','F#','G','G#','A','A#','B']

def _midi_note_to_name_octave(note: int):
    return _MIDI_NOTE_NAMES[note % 12], (note // 12) - 1

def _midi_note_to_freq(note: int) -> float:
    return 440.0 * (2.0 ** ((note - 69) / 12.0))

MIDI_CC_MAP: dict = {
    1:  "lfo_depth",
    3:  "lfo_rate",
    7:  "volume",
    12: "osc_mix",
    13: "drive",
    64: "__sustain__",
    72: "release",
    73: "attack",
    74: "filter_cutoff",
    75: "decay",
    91: "reverb",
    93: "chorus_mix",
    95: "delay_feedback",
}

# ── Presets ──────────────────────────────────────────────────────────────────
PRESET_FILE = os.path.expanduser("~/.minisynth_presets.json")

def _default_params() -> dict:
    return {
        "waveform": "sine", "osc2_wave": "square", "osc_mix": 0.0,
        "volume": 0.6, "vco_detune": 0.0,
        "attack": 0.01, "decay": 0.10, "sustain": 0.80, "release": 0.30,
        "lfo_rate": 2.0, "lfo_depth": 0.0,
        "filter_type": "low", "filter_cutoff": 2000.0,
        "chorus_detune": 10.0, "chorus_mix": 0.0,
        "drive": 1.0,
        "delay_time": 0.25, "delay_feedback": 0.0,
        "reverb": 0.0,
        "arp_rate": 120, "arp_pattern": "UP",
        "octave_shift": 0, "pitch_bend": 0.0,
    }

BUILTIN_PRESETS = {
    "Init":    _default_params(),
    "Warm Pad": {**_default_params(),
        "waveform": "sine", "osc2_wave": "sawtooth", "osc_mix": 0.3,
        "vco_detune": 5.0, "attack": 0.4, "decay": 0.3, "sustain": 0.85, "release": 1.2,
        "lfo_rate": 0.8, "lfo_depth": 0.1, "filter_cutoff": 1200.0,
        "chorus_detune": 15.0, "chorus_mix": 0.4,
        "delay_time": 0.35, "delay_feedback": 0.25, "reverb": 0.5},
    "Lead":    {**_default_params(),
        "waveform": "sawtooth", "osc2_wave": "square", "osc_mix": 0.2,
        "volume": 0.7, "vco_detune": 3.0,
        "attack": 0.01, "decay": 0.08, "sustain": 0.7, "release": 0.15,
        "lfo_rate": 5.0, "lfo_depth": 0.15, "filter_cutoff": 3000.0,
        "chorus_mix": 0.2, "drive": 3.0,
        "delay_time": 0.2, "delay_feedback": 0.3, "reverb": 0.2},
    "Bass":    {**_default_params(),
        "waveform": "square", "osc2_wave": "sawtooth", "osc_mix": 0.4,
        "volume": 0.8, "attack": 0.01, "decay": 0.2, "sustain": 0.5, "release": 0.1,
        "filter_cutoff": 600.0, "chorus_mix": 0.1, "drive": 5.0,
        "delay_time": 0.1, "delay_feedback": 0.1, "reverb": 0.1},
    "Pluck":   {**_default_params(),
        "waveform": "sawtooth", "volume": 0.7,
        "attack": 0.001, "decay": 0.3, "sustain": 0.1, "release": 0.4,
        "filter_cutoff": 4000.0, "drive": 2.0,
        "delay_time": 0.3, "delay_feedback": 0.4, "reverb": 0.3},
    "Organ":   {**_default_params(),
        "waveform": "sine", "osc2_wave": "square", "osc_mix": 0.35,
        "volume": 0.7, "attack": 0.01, "decay": 0.01, "sustain": 1.0, "release": 0.05,
        "filter_type": "none", "lfo_rate": 6.0, "lfo_depth": 0.05,
        "chorus_mix": 0.2, "drive": 1.5, "reverb": 0.2},
    "Strings": {**_default_params(),
        "waveform": "sawtooth", "osc2_wave": "sawtooth", "osc_mix": 0.5,
        "volume": 0.6, "vco_detune": 8.0,
        "attack": 0.3, "decay": 0.2, "sustain": 0.9, "release": 0.8,
        "filter_cutoff": 1500.0, "chorus_detune": 20.0, "chorus_mix": 0.5,
        "delay_time": 0.4, "delay_feedback": 0.2, "reverb": 0.6},
}

# ── Synthesis engine ─────────────────────────────────────────────────────────

def _generate_wave(waveform: str, freq: float, duration: float,
                   sample_rate: int = SAMPLE_RATE) -> np.ndarray:
    t = np.linspace(0, duration, int(sample_rate * duration), endpoint=False)
    if waveform == "sine":
        return np.sin(2 * np.pi * freq * t)
    elif waveform == "square":
        return np.sign(np.sin(2 * np.pi * freq * t))
    elif waveform == "sawtooth":
        return 2 * (t * freq - np.floor(0.5 + t * freq))
    return np.zeros_like(t)


def _apply_lfo(signal: np.ndarray, rate: float, depth: float,
               sample_rate: int = SAMPLE_RATE) -> np.ndarray:
    if depth < 0.001:
        return signal
    t = np.arange(len(signal)) / sample_rate
    return signal * (1.0 + depth * np.sin(2 * np.pi * rate * t))


def _apply_filter(signal: np.ndarray, cutoff: float, ftype: str,
                  sample_rate: int = SAMPLE_RATE) -> np.ndarray:
    from scipy.signal import butter, lfilter
    nyq = sample_rate / 2
    fc = max(20.0, min(float(cutoff), nyq - 1.0))
    b, a = butter(2, fc / nyq, btype=ftype)
    return lfilter(b, a, signal)


def _apply_reverb(signal: np.ndarray, amount: float,
                  sample_rate: int = SAMPLE_RATE) -> np.ndarray:
    if amount < 0.01:
        return signal
    out = signal.copy().astype(np.float64)
    for d_ms in [29.7, 37.1, 41.1, 43.7]:
        d = int(d_ms * 0.001 * sample_rate)
        delayed = np.zeros_like(out)
        delayed[d:] = out[:-d]
        out += amount * delayed * 0.25
    peak = np.max(np.abs(out))
    return out / peak if peak > 1e-6 else out


def _apply_delay(signal: np.ndarray, delay_time: float, feedback: float,
                 sample_rate: int = SAMPLE_RATE) -> np.ndarray:
    if delay_time < 0.01 or feedback < 0.01:
        return signal
    d = int(delay_time * sample_rate)
    out = signal.copy().astype(np.float64)
    amp, offset = feedback, d
    while offset < len(out) and amp > 0.005:
        out[offset:] += signal[:len(out) - offset] * amp
        amp *= feedback
        offset += d
    peak = np.max(np.abs(out))
    return out / peak if peak > 1e-6 else out


def synthesize(freq: float, params: dict) -> pygame.mixer.Sound:
    attack_s  = max(0.001, params.get("attack",  0.01))
    decay_s   = max(0.001, params.get("decay",   0.10))
    sustain_l = max(0.0, min(1.0, params.get("sustain", 0.80)))
    release_s = max(0.001, params.get("release", 0.30))
    hold_s    = 0.7
    duration  = attack_s + decay_s + hold_s + release_s
    n = int(SAMPLE_RATE * duration)

    # Oscillators
    wave = _generate_wave(params["waveform"], freq, duration)
    osc_mix = params.get("osc_mix", 0.0)
    if osc_mix > 0.001:
        w2 = _generate_wave(params.get("osc2_wave", "square"), freq, duration)
        wave = wave * (1.0 - osc_mix) + w2 * osc_mix

    # Chorus
    chorus_mix = params.get("chorus_mix", 0.0)
    if chorus_mix > 0.001:
        fc = freq * (2.0 ** (params.get("chorus_detune", 10.0) / 1200.0))
        wc = _generate_wave(params["waveform"], fc, duration)
        d_smp = int(0.013 * SAMPLE_RATE)
        wcd = np.zeros(n)
        wcd[d_smp:] = wc[:n - d_smp]
        wave = wave[:n] * (1.0 - chorus_mix * 0.5) + wcd * (chorus_mix * 0.5)

    # Distortion
    drive = params.get("drive", 1.0)
    if drive > 1.05:
        th = math.tanh(drive)
        wave = np.tanh(drive * wave[:n]) / (th if th > 1e-6 else 1.0)

    # LFO
    wave = _apply_lfo(wave[:n], params["lfo_rate"], params["lfo_depth"])

    # Filter
    if params["filter_type"] != "none":
        wave = _apply_filter(wave, params["filter_cutoff"], params["filter_type"])

    # ADSR envelope
    a_s = int(attack_s * SAMPLE_RATE)
    d_s = int(decay_s  * SAMPLE_RATE)
    h_s = int(hold_s   * SAMPLE_RATE)
    r_s = int(release_s * SAMPLE_RATE)
    env = np.zeros(n)
    p = 0
    for length, v0, v1 in [
            (a_s, 0.0, 1.0),
            (d_s, 1.0, sustain_l),
            (h_s, sustain_l, sustain_l),
            (r_s, sustain_l, 0.0)]:
        e = min(p + length, n)
        if p < n:
            env[p:e] = np.linspace(v0, v1, max(1, e - p))
        p = e

    wave = wave[:n] * env * params["volume"]
    wave = _apply_delay(wave, params.get("delay_time", 0.0),
                        params.get("delay_feedback", 0.0))
    wave = _apply_reverb(wave, params["reverb"])

    pcm = np.clip(wave * 32767, -32767, 32767).astype(np.int16)
    return pygame.sndarray.make_sound(pcm)


# ── Widgets ──────────────────────────────────────────────────────────────────

class Knob(tk.Canvas):
    def __init__(self, master, label="", from_=0.0, to=1.0, value=0.5,
                 command=None, param_name=None, right_click_cmd=None, **kw):
        size = 48
        super().__init__(master, width=size, height=size + 18,
                         bg=BG, highlightthickness=0, **kw)
        self._from = from_; self._to = to; self._value = value
        self._cmd = command; self._label = label; self._size = size
        self._drag_y = None; self._armed = False
        self.param_name = param_name
        self._right_click_cmd = right_click_cmd
        self._draw()
        self.bind("<ButtonPress-1>",   self._on_press)
        self.bind("<B1-Motion>",       self._on_drag)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<ButtonPress-3>",   self._on_right_click)

    def _norm(self):
        return (self._value - self._from) / (self._to - self._from)

    def _draw(self):
        self.delete("all")
        cx = cy = self._size // 2
        r = self._size // 2 - 4
        rim = LEARN_COL if self._armed else KNOB_RIM
        self.create_oval(cx-r, cy-r, cx+r, cy+r, fill=KNOB_BG, outline=rim, width=2)
        self.create_arc(cx-r+4, cy-r+4, cx+r-4, cy+r-4,
                        start=225, extent=-270, outline=ACCENT, style="arc", width=3)
        self.create_arc(cx-r+4, cy-r+4, cx+r-4, cy+r-4,
                        start=225, extent=-270*self._norm(), outline=rim,
                        style="arc", width=3)
        angle = math.radians(225 - 270 * self._norm())
        pr = r - 8
        px = cx + pr * math.cos(angle)
        py = cy - pr * math.sin(angle)
        self.create_oval(px-3, py-3, px+3, py+3, fill=rim, outline="")
        self.create_text(self._size//2, self._size+9, text=self._label,
                         fill=DIMTEXT, font=("Helvetica", 7, "bold"))
        span = self._to - self._from
        fmt = f"{self._value:.2f}" if span < 10 else f"{self._value:.0f}"
        self.create_text(self._size//2, cy, text=fmt, fill=TEXT,
                         font=("Helvetica", 8, "bold"))

    def _on_press(self, e):
        self._drag_y = e.y

    def _on_drag(self, e):
        if self._drag_y is None:
            return
        delta = (self._drag_y - e.y) / 100.0
        self._drag_y = e.y
        self._value = max(self._from,
                          min(self._to, self._value + delta * (self._to - self._from)))
        self._draw()
        if self._cmd:
            self._cmd(self._value)

    def _on_release(self, e):
        self._drag_y = None

    def _on_right_click(self, e):
        if self._right_click_cmd:
            self._right_click_cmd()

    def get(self):
        return self._value

    def set(self, v):
        self._value = max(self._from, min(self._to, v))
        self._draw()

    def arm(self):
        self._armed = True;  self._draw()

    def disarm(self):
        self._armed = False; self._draw()


class WaveformSelector(tk.Canvas):
    WAVES = ["sine", "square", "sawtooth"]
    ICONS = {
        "sine":     [(0,0),(8,-12),(16,0),(24,12),(32,0)],
        "square":   [(0,0),(0,-12),(16,-12),(16,12),(32,12),(32,0)],
        "sawtooth": [(0,12),(0,-12),(32,12)],
    }

    def __init__(self, master, command=None, **kw):
        super().__init__(master, width=80, height=82,
                         bg=BG, highlightthickness=0, **kw)
        self._index  = 0
        self._cmd    = command
        self._drag_x = None
        self._draw()
        self.bind("<ButtonPress-1>",   self._on_press)
        self.bind("<B1-Motion>",       self._on_drag)
        self.bind("<ButtonRelease-1>", self._on_release)

    def _draw(self):
        self.delete("all")
        cx, cy, r = 40, 34, 28
        self.create_oval(cx-r, cy-r, cx+r, cy+r,
                         fill=KNOB_BG, outline=KNOB_RIM, width=3)
        for i in range(len(self.WAVES)):
            angle = math.radians(90 - i * (360 / len(self.WAVES)))
            x1 = cx + (r-4)  * math.cos(angle)
            y1 = cy - (r-4)  * math.sin(angle)
            x2 = cx + (r-12) * math.cos(angle)
            y2 = cy - (r-12) * math.sin(angle)
            self.create_line(x1, y1, x2, y2,
                             fill=KNOB_RIM if i == self._index else DIMTEXT, width=2)
        angle = math.radians(90 - self._index * (360 / len(self.WAVES)))
        pr = r - 16
        self.create_line(cx, cy,
                         cx + pr * math.cos(angle),
                         cy - pr * math.sin(angle), fill=KNOB_RIM, width=3)
        self.create_oval(cx-4, cy-4, cx+4, cy+4, fill=KNOB_RIM, outline="")
        wave = self.WAVES[self._index]
        pts  = self.ICONS[wave]
        ox, oy = cx - 16, cy
        scaled = [(ox + x, oy + y // 1.5) for x, y in pts]
        for i in range(len(scaled) - 1):
            self.create_line(*scaled[i], *scaled[i+1], fill=TEXT, width=2, smooth=True)
        self.create_text(cx, 72, text=wave.upper(),
                         fill=KNOB_RIM, font=("Helvetica", 9, "bold"))

    def _on_press(self, e): self._drag_x = e.x

    def _on_drag(self, e):
        if self._drag_x is None:
            return
        dx = e.x - self._drag_x
        if abs(dx) > 25:
            self._index = (self._index + (1 if dx > 0 else -1)) % len(self.WAVES)
            self._drag_x = e.x
            self._draw()
            if self._cmd:
                self._cmd(self.WAVES[self._index])

    def _on_release(self, e): self._drag_x = None

    def get(self): return self.WAVES[self._index]

    def set_wave(self, waveform: str):
        if waveform in self.WAVES:
            self._index = self.WAVES.index(waveform)
            self._draw()


class PitchBend(tk.Canvas):
    W, H = 32, 72

    def __init__(self, master, command=None, **kw):
        super().__init__(master, width=self.W, height=self.H,
                         bg=KNOB_BG, highlightthickness=0, **kw)
        self._value   = 0.0
        self._command = command
        self._start_y = None
        self._start_v = 0.0
        self._draw()
        self.bind("<ButtonPress-1>",   self._press)
        self.bind("<B1-Motion>",       self._drag)
        self.bind("<ButtonRelease-1>", self._release)

    def _draw(self):
        self.delete("all")
        w, strip_h = self.W, 48
        cx = w // 2
        self.create_rectangle(cx-4, 3, cx+4, strip_h-3, fill=ACCENT, outline="")
        cy = strip_h // 2
        self.create_line(4, cy, w-4, cy, fill=KNOB_RIM, width=1, dash=(3, 2))
        ty = int(cy - self._value * (cy - 8))
        self.create_rectangle(3, ty-5, w-3, ty+5, fill=KNOB_RIM, outline=TEXT, width=1)
        self.create_text(cx, strip_h + 6,  text="BEND",
                         fill=DIMTEXT, font=("Helvetica", 6, "bold"))
        semis = self._value * 2
        val_txt = f"{semis:+.1f}" if abs(semis) > 0.05 else "±0"
        self.create_text(cx, strip_h + 16, text=val_txt,
                         fill=KNOB_RIM, font=("Helvetica", 6))

    def _press(self, e):
        self._start_y = e.y
        self._start_v = self._value

    def _drag(self, e):
        if self._start_y is None:
            return
        self._value = max(-1.0, min(1.0,
                           self._start_v + (self._start_y - e.y) / 40.0))
        self._draw()
        if self._command:
            self._command(self._value)

    def _release(self, e):
        self._start_y = None
        self._spring_back()

    def _spring_back(self):
        if abs(self._value) < 0.03:
            self._value = 0.0
            self._draw()
            if self._command:
                self._command(0.0)
            return
        self._value *= 0.45
        self._draw()
        if self._command:
            self._command(self._value)
        self.after(16, self._spring_back)

    def set(self, v):
        self._value = max(-1.0, min(1.0, v))
        self._draw()


class Piano(tk.Canvas):
    NOTES = []
    for _oct in [4, 5]:
        for _n, _nm in enumerate(["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"]):
            _freq = 261.63 * (2 ** ((_oct - 4) + _n / 12))
            NOTES.append((_nm, _oct, _freq, "#" in _nm))

    WHITE_NOTES = [(n, o, f) for n, o, f, b in NOTES if not b]
    BLACK_NOTES = [(n, o, f, i) for i, (n, o, f, b) in enumerate(NOTES) if b]
    WW, WH, BW, BH = 36, 80, 22, 50

    def __init__(self, master, on_press=None, on_release=None, **kw):
        super().__init__(master, height=self.WH + 2,
                         bg=BG, highlightthickness=0, **kw)
        self._on_press   = on_press
        self._on_release = on_release
        self._pressed    = set()
        self._white_rects = []
        self._black_rects = []
        self._draw_keys()
        self.bind("<ButtonPress-1>",   self._click)
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<Configure>",       self._on_resize)

    def _on_resize(self, event):
        new_ww = max(28, event.width // 14)
        if new_ww != self.WW:
            self.WW = new_ww
            self.BW = max(16, int(new_ww * 0.60))
            self._draw_keys()

    def _wx(self, i): return 1 + i * self.WW

    def _draw_keys(self):
        self.delete("all")
        self._white_rects = []
        for i, (name, octave, freq) in enumerate(self.WHITE_NOTES):
            x   = self._wx(i)
            col = KEY_PRESS if (name, octave) in self._pressed else WHITE_KEY
            rid = self.create_rectangle(x, 1, x + self.WW - 1, self.WH,
                                        fill=col, outline=ACCENT, width=1)
            self._white_rects.append((rid, name, octave, freq))
            if name == "C":
                self.create_text(x + self.WW//2, self.WH - 10,
                                 text=f"C{octave}", fill=ACCENT,
                                 font=("Helvetica", 7))
        BLACK_OFFSETS = [0, 1, 3, 4, 5]
        self._black_rects = []
        for oct_i in range(2):
            base = oct_i * 7
            oct_blacks = [(n, o, f, ai) for n, o, f, ai in self.BLACK_NOTES
                          if o == (4 + oct_i)]
            for wi, (name, _, freq, _ai) in zip(BLACK_OFFSETS, oct_blacks):
                x   = self._wx(base + wi) + self.WW - self.BW // 2 - 1
                col = KEY_PRESS if (name, 4+oct_i) in self._pressed else BLACK_KEY
                rid = self.create_rectangle(x, 1, x + self.BW, self.BH,
                                            fill=col, outline=KNOB_RIM, width=1)
                self._black_rects.append((rid, name, 4+oct_i, freq))

    def _hit_key(self, x, y):
        for _, (rid, name, octave, freq) in enumerate(self._black_rects):
            x1, y1, x2, y2 = self.coords(rid)
            if x1 <= x <= x2 and y1 <= y <= y2:
                return name, octave, freq
        for _, (rid, name, octave, freq) in enumerate(self._white_rects):
            x1, y1, x2, y2 = self.coords(rid)
            if x1 <= x <= x2 and y1 <= y <= y2:
                return name, octave, freq
        return None

    def _click(self, e):
        hit = self._hit_key(e.x, e.y)
        if hit:
            name, octave, freq = hit
            self._pressed.add((name, octave))
            self._draw_keys()
            if self._on_press:
                self._on_press(name, octave, freq)

    def _release(self, e):
        for name, octave in list(self._pressed):
            if self._on_release:
                self._on_release(name, octave)
        self._pressed.clear()
        self._draw_keys()

    def highlight_key(self, name, octave):
        self._pressed.add((name, octave))
        self._draw_keys()

    def unhighlight_key(self, name, octave):
        self._pressed.discard((name, octave))
        self._draw_keys()


# ── Main application ─────────────────────────────────────────────────────────

class MiniSynth(tk.Tk):

    def __init__(self):
        super().__init__()
        self.title("MiniSynth")
        self.configure(bg=BG)
        self.resizable(False, False)
        self.geometry("960x700")

        self._params      = _default_params()
        self._voices      = {}           # note_id → pygame.mixer.Channel
        self._sustained   = set()        # note_ids held by sustain pedal
        self._sustain_on  = False
        self._synth_cache = OrderedDict()
        self._cache_max   = 80

        # MIDI
        self._midi_port     = None
        self._midi_queue    = queue.Queue()
        self._midi_active   = False
        self._midi_note_map = {}         # midi note# → (name, octave)
        self._midi_learn    = False
        self._learn_target  = None       # Knob currently armed
        self._param_knobs   = {}         # param_name → Knob

        # Arpeggiator
        self._arp_held      = []         # [(freq, note_id), ...]
        self._arp_index     = 0
        self._arp_after_id  = None
        self._arp_active    = False

        self._build_ui()
        self._start_midi_poll()

    # ── UI ───────────────────────────────────────────────────────────────────

    def _build_ui(self):
        tk.Label(self, text="MINI SYNTH", bg=BG, fg=KNOB_RIM,
                 font=("Helvetica", 16, "bold")).pack(pady=(6, 1))
        tk.Label(self, text="SOFTWARE SYNTHESIZER", bg=BG, fg=DIMTEXT,
                 font=("Helvetica", 7)).pack(pady=(0, 4))

        main = tk.Frame(self, bg=PANEL)
        main.pack(padx=16, pady=4, fill="x")

        row1 = tk.Frame(main, bg=PANEL)
        row1.pack(fill="x", padx=10, pady=8)
        self._build_vco_panel(row1)
        self._build_wave_panel(row1)
        self._build_osc2_panel(row1)
        self._build_adsr_panel(row1)
        self._build_lfo_panel(row1)
        self._build_filter_panel(row1)

        row2 = tk.Frame(main, bg=PANEL)
        row2.pack(fill="x", padx=10, pady=(0, 8))
        self._build_chorus_panel(row2)
        self._build_dist_panel(row2)
        self._build_delay_panel(row2)
        self._build_reverb_panel(row2)

        self._build_midi_bar(main)
        self._build_perf_bar(main)

        kb_frame = tk.Frame(self, bg=PANEL)
        kb_frame.pack(padx=16, pady=(0, 12), fill="x")
        tk.Label(kb_frame, text="KEYBOARD", bg=PANEL, fg=DIMTEXT,
                 font=("Helvetica", 8, "bold")).pack(pady=(8, 4))
        self._piano = Piano(kb_frame,
                            on_press=self._key_pressed,
                            on_release=self._key_released)
        self._piano.pack(pady=(0, 10), fill="x")

    def _section(self, parent, title):
        f = tk.Frame(parent, bg=ACCENT)
        f.pack(side="left", padx=4, pady=2, fill="y")
        tk.Label(f, text=title, bg=ACCENT, fg=DIMTEXT,
                 font=("Helvetica", 7, "bold")).pack(pady=(3, 1))
        inner = tk.Frame(f, bg=PANEL)
        inner.pack(padx=3, pady=(0, 3), fill="both", expand=True)
        return inner

    def _knob(self, parent, label, from_, to, value, param, **kw):
        k = Knob(parent, label=label, from_=from_, to=to, value=value,
                 command=lambda v: self._set(param, v),
                 param_name=param,
                 right_click_cmd=lambda p=param: self._arm_learn(p),
                 **kw)
        self._param_knobs[param] = k
        return k

    def _build_vco_panel(self, parent):
        f = self._section(parent, "VCO")
        self._knob(f, "DETUNE", -50, 50, 0, "vco_detune").pack(padx=6, pady=3)
        self._knob(f, "VOLUME",  0,  1, 0.6, "volume").pack(padx=6, pady=3)

    def _build_wave_panel(self, parent):
        f = self._section(parent, "WAVE ◄►")
        self._wave_sel = WaveformSelector(
            f, command=lambda w: self._set("waveform", w))
        self._wave_sel.pack(padx=6, pady=3)

    def _build_osc2_panel(self, parent):
        f = self._section(parent, "OSC2 ◄►")
        self._osc2_sel = WaveformSelector(
            f, command=lambda w: self._set("osc2_wave", w))
        self._osc2_sel.set_wave("square")
        self._osc2_sel.pack(padx=6, pady=3)
        self._knob(f, "MIX", 0, 1, 0, "osc_mix").pack(padx=6, pady=3)

    def _build_adsr_panel(self, parent):
        f = self._section(parent, "ADSR")
        grid = tk.Frame(f, bg=PANEL)
        grid.pack(padx=4, pady=6)
        for i, (lbl, p, lo, hi, val) in enumerate([
                ("ATK", "attack",  0.001, 2.0,  0.01),
                ("DCY", "decay",   0.001, 2.0,  0.10),
                ("SUS", "sustain", 0.0,   1.0,  0.80),
                ("REL", "release", 0.001, 3.0,  0.30)]):
            self._knob(grid, lbl, lo, hi, val, p).grid(
                row=i // 2, column=i % 2, padx=3, pady=2)

    def _build_lfo_panel(self, parent):
        f = self._section(parent, "LFO")
        self._knob(f, "RATE",  0.1, 20, 2.0, "lfo_rate").pack(padx=6, pady=3)
        self._knob(f, "DEPTH", 0,   1,  0.0, "lfo_depth").pack(padx=6, pady=3)

    def _build_filter_panel(self, parent):
        f = self._section(parent, "FILTER")
        bf = tk.Frame(f, bg=PANEL)
        bf.pack(pady=(8, 4))
        self._filter_var = tk.StringVar(value="low")
        for lbl, val in [("LP", "low"), ("HP", "high"), ("OFF", "none")]:
            tk.Radiobutton(bf, text=lbl, variable=self._filter_var, value=val,
                           command=self._filter_changed,
                           bg=PANEL, fg=TEXT, selectcolor=KNOB_RIM,
                           activebackground=PANEL, font=("Helvetica", 8, "bold"),
                           indicatoron=0, padx=5, pady=3,
                           relief="flat", bd=0, highlightthickness=0
                           ).pack(side="left", padx=2)
        self._knob(f, "CUTOFF", 20, 20000, 2000, "filter_cutoff").pack(padx=6, pady=3)

    def _build_chorus_panel(self, parent):
        f = self._section(parent, "CHORUS")
        self._knob(f, "DETUNE", 0, 50, 10, "chorus_detune").pack(padx=6, pady=3)
        self._knob(f, "MIX",    0,  1,  0, "chorus_mix").pack(padx=6, pady=3)

    def _build_dist_panel(self, parent):
        f = self._section(parent, "DRIVE")
        self._knob(f, "DRIVE", 1, 20, 1, "drive").pack(padx=6, pady=3)

    def _build_delay_panel(self, parent):
        f = self._section(parent, "DELAY")
        self._knob(f, "TIME",     0.01, 1.0, 0.25, "delay_time").pack(padx=6, pady=3)
        self._knob(f, "FEEDBACK", 0,    0.9, 0.0,  "delay_feedback").pack(padx=6, pady=3)

    def _build_reverb_panel(self, parent):
        f = self._section(parent, "REVERB")
        self._knob(f, "AMOUNT", 0, 1, 0, "reverb").pack(padx=8, pady=4)

    def _build_midi_bar(self, parent):
        bar = tk.Frame(parent, bg=ACCENT)
        bar.pack(fill="x", padx=10, pady=(0, 4))
        inner = tk.Frame(bar, bg=PANEL)
        inner.pack(fill="x", padx=2, pady=2)

        tk.Label(inner, text="MIDI IN", bg=PANEL, fg=DIMTEXT,
                 font=("Helvetica", 8, "bold")).pack(side="left", padx=(10, 6))

        self._midi_led = tk.Canvas(inner, width=12, height=12,
                                   bg=PANEL, highlightthickness=0)
        self._midi_led.pack(side="left", padx=(0, 8), pady=6)
        self._led_oval = self._midi_led.create_oval(1,1,11,11, fill=DIMTEXT)

        if not MIDI_AVAILABLE:
            tk.Label(inner, bg=PANEL, fg=KNOB_RIM, font=("Helvetica", 8),
                     text="MIDI unavailable — pip install python-rtmidi mido"
                     ).pack(side="left")
            return

        self._midi_port_var = tk.StringVar(value="— no device —")
        self._midi_combo = ttk.Combobox(inner, textvariable=self._midi_port_var,
                                        state="readonly", width=30,
                                        font=("Helvetica", 8))
        self._midi_combo.pack(side="left", padx=(0, 6), pady=6)
        self._midi_combo.bind("<<ComboboxSelected>>", self._on_midi_port_select)

        tk.Button(inner, text="Refresh", bg=ACCENT, fg=TEXT,
                  font=("Helvetica", 8), relief="flat", padx=6,
                  command=self._refresh_midi_ports).pack(side="left")

        self._learn_btn = tk.Button(inner, text="LEARN", bg=ACCENT, fg=TEXT,
                                     font=("Helvetica", 8, "bold"), relief="flat",
                                     padx=6, command=self._toggle_learn)
        self._learn_btn.pack(side="left", padx=6)

        self._midi_status = tk.Label(inner, text="", bg=PANEL, fg=DIMTEXT,
                                      font=("Helvetica", 8))
        self._midi_status.pack(side="left", padx=6)

        self._refresh_midi_ports()

    def _build_perf_bar(self, parent):
        bar = tk.Frame(parent, bg=ACCENT)
        bar.pack(fill="x", padx=10, pady=(0, 6))
        inner = tk.Frame(bar, bg=PANEL)
        inner.pack(fill="x", padx=2, pady=2)

        # Pitch bend
        pb_frame = tk.Frame(inner, bg=PANEL)
        pb_frame.pack(side="left", padx=(10, 16), pady=6)
        self._pitch_bend = PitchBend(pb_frame, command=self._on_pitch_bend)
        self._pitch_bend.pack()

        # Octave shift
        oct_frame = tk.Frame(inner, bg=PANEL)
        oct_frame.pack(side="left", padx=(0, 16), pady=6)
        tk.Label(oct_frame, text="OCTAVE", bg=PANEL, fg=DIMTEXT,
                 font=("Helvetica", 7, "bold")).pack()
        oct_btns = tk.Frame(oct_frame, bg=PANEL)
        oct_btns.pack()
        tk.Button(oct_btns, text="◄", bg=ACCENT, fg=TEXT, font=("Helvetica", 10),
                  relief="flat", padx=6,
                  command=lambda: self._shift_octave(-1)).pack(side="left")
        self._oct_label = tk.Label(oct_btns, text=" ±0 ", bg=PANEL, fg=KNOB_RIM,
                                    font=("Helvetica", 10, "bold"))
        self._oct_label.pack(side="left")
        tk.Button(oct_btns, text="►", bg=ACCENT, fg=TEXT, font=("Helvetica", 10),
                  relief="flat", padx=6,
                  command=lambda: self._shift_octave(+1)).pack(side="left")

        # Arpeggiator
        arp_frame = tk.Frame(inner, bg=PANEL)
        arp_frame.pack(side="left", padx=(0, 16), pady=6)
        tk.Label(arp_frame, text="ARPEGGIATOR", bg=PANEL, fg=DIMTEXT,
                 font=("Helvetica", 7, "bold")).pack()
        arp_row = tk.Frame(arp_frame, bg=PANEL)
        arp_row.pack()

        self._arp_btn = tk.Button(arp_row, text="OFF", bg=ACCENT, fg=DIMTEXT,
                                   font=("Helvetica", 8, "bold"), relief="flat",
                                   padx=6, command=self._toggle_arp)
        self._arp_btn.pack(side="left", padx=(0, 6))

        tk.Label(arp_row, text="BPM", bg=PANEL, fg=DIMTEXT,
                 font=("Helvetica", 7)).pack(side="left")
        self._arp_rate_var = tk.IntVar(value=120)
        tk.Spinbox(arp_row, from_=40, to=300, textvariable=self._arp_rate_var,
                   width=4, bg=ACCENT, fg=TEXT, buttonbackground=ACCENT,
                   relief="flat", font=("Helvetica", 8),
                   command=lambda: self._set("arp_rate", self._arp_rate_var.get())
                   ).pack(side="left", padx=4)

        self._arp_pat_var = tk.StringVar(value="UP")
        ttk.Combobox(arp_row, textvariable=self._arp_pat_var, state="readonly",
                     values=["UP", "DOWN", "UP-DN", "RND"], width=6,
                     font=("Helvetica", 8)
                     ).pack(side="left")
        self._arp_pat_var.trace_add("write",
            lambda *_: self._set("arp_pattern", self._arp_pat_var.get()))

        # Presets
        pre_frame = tk.Frame(inner, bg=PANEL)
        pre_frame.pack(side="left", padx=(0, 10), pady=6)
        tk.Label(pre_frame, text="PRESETS", bg=PANEL, fg=DIMTEXT,
                 font=("Helvetica", 7, "bold")).pack()
        pre_row = tk.Frame(pre_frame, bg=PANEL)
        pre_row.pack()

        self._preset_var = tk.StringVar(value="Init")
        self._preset_combo = ttk.Combobox(pre_row, textvariable=self._preset_var,
                                           state="readonly", width=14,
                                           font=("Helvetica", 8))
        self._preset_combo.pack(side="left", padx=(0, 4))
        self._preset_combo.bind("<<ComboboxSelected>>",
                                lambda _: self._load_preset(self._preset_var.get()))

        tk.Button(pre_row, text="SAVE", bg=ACCENT, fg=TEXT,
                  font=("Helvetica", 8), relief="flat", padx=4,
                  command=self._save_preset).pack(side="left", padx=2)
        tk.Button(pre_row, text="DEL", bg=ACCENT, fg=TEXT,
                  font=("Helvetica", 8), relief="flat", padx=4,
                  command=self._delete_preset).pack(side="left")

        self._refresh_preset_list()

    # ── MIDI port management ─────────────────────────────────────────────────

    def _refresh_midi_ports(self):
        if not MIDI_AVAILABLE:
            return
        ports = mido.get_input_names()
        display = ports or ["— no device —"]
        self._midi_combo["values"] = display
        if self._midi_port_var.get() not in ports:
            self._midi_port_var.set(display[0])
            if ports:
                self._open_midi_port(ports[0])
        self._midi_status.config(
            text=f"{len(ports)} device(s)" if ports else "No devices found")

    def _on_midi_port_select(self, _=None):
        name = self._midi_port_var.get()
        if name and name != "— no device —":
            self._open_midi_port(name)

    def _open_midi_port(self, name: str):
        if self._midi_port:
            try: self._midi_port.close()
            except Exception: pass
            self._midi_port = None
        try:
            self._midi_port = mido.open_input(name, callback=self._midi_callback)
            self._midi_status.config(text=f"Connected: {name[:30]}")
        except Exception as exc:
            self._midi_queue.put({"type": "error", "msg": str(exc)})

    # ── MIDI callback — C++ thread: queue only ───────────────────────────────

    def _midi_callback(self, msg):
        if msg.type == "note_on" and msg.velocity > 0:
            self._midi_queue.put({"type": "note_on",
                                  "note": msg.note, "velocity": msg.velocity})
        elif msg.type in ("note_off",) or \
                (msg.type == "note_on" and msg.velocity == 0):
            self._midi_queue.put({"type": "note_off", "note": msg.note})
        elif msg.type == "control_change":
            self._midi_queue.put({"type": "cc",
                                  "control": msg.control, "value": msg.value})
        elif msg.type == "pitchwheel":
            self._midi_queue.put({"type": "pitchwheel", "pitch": msg.pitch})

    # ── Queue poll — Tk main thread ──────────────────────────────────────────

    def _start_midi_poll(self):
        self._poll_midi_queue()

    def _poll_midi_queue(self):
        try:
            while True:
                ev = self._midi_queue.get_nowait()
                self._dispatch_midi(ev)
        except queue.Empty:
            pass
        except tk.TclError:
            return
        finally:
            try: self.after(10, self._poll_midi_queue)
            except tk.TclError: pass

    def _dispatch_midi(self, ev):
        t = ev["type"]
        self._flash_led()
        if t == "note_on":
            self._midi_note_on(ev["note"], ev["velocity"])
        elif t == "note_off":
            self._midi_note_off(ev["note"])
        elif t == "cc":
            self._handle_cc(ev["control"], ev["value"])
        elif t == "pitchwheel":
            norm = ev["pitch"] / 8192.0
            self._on_pitch_bend(norm)
            self._pitch_bend.set(norm)
        elif t == "error" and MIDI_AVAILABLE:
            self._midi_status.config(text=f"Error: {ev['msg'][:40]}")

    def _midi_note_on(self, note: int, velocity: int):
        name, octave = _midi_note_to_name_octave(note)
        freq = _midi_note_to_freq(note)
        note_id = f"m{note}"
        self._note_on(note_id, freq, velocity / 127.0)
        kb_octave_base = 4
        if kb_octave_base <= octave <= kb_octave_base + 1:
            self._piano.highlight_key(name, octave)
            self._midi_note_map[note] = (name, octave)

    def _midi_note_off(self, note: int):
        self._note_off(f"m{note}")
        if note in self._midi_note_map:
            name, octave = self._midi_note_map.pop(note)
            self._piano.unhighlight_key(name, octave)

    # ── CC handler ───────────────────────────────────────────────────────────

    def _handle_cc(self, cc: int, value: int):
        # MIDI learn intercept
        if self._midi_learn and self._learn_target:
            MIDI_CC_MAP[cc] = self._learn_target
            self._disarm_learn()
            return

        param = MIDI_CC_MAP.get(cc)
        if param is None:
            return

        if param == "__sustain__":
            self._set_sustain(value >= 64)
            return

        norm = value / 127.0
        # Scale to param range
        if param == "filter_cutoff":
            scaled = 20.0 * (1000.0 ** norm)
        elif param in ("attack", "decay", "release"):
            scaled = 0.001 + norm * 2.999
        elif param in ("lfo_rate",):
            scaled = 0.1 + norm * 19.9
        elif param == "drive":
            scaled = 1.0 + norm * 19.0
        elif param == "delay_time":
            scaled = 0.01 + norm * 0.99
        else:
            scaled = norm

        self._set(param, scaled)
        if param in self._param_knobs:
            self._param_knobs[param].set(scaled)

    # ── Pitch bend ───────────────────────────────────────────────────────────

    def _on_pitch_bend(self, norm: float):
        self._params["pitch_bend"] = norm

    # ── LED ──────────────────────────────────────────────────────────────────

    def _flash_led(self):
        self._midi_led.itemconfig(self._led_oval, fill=KNOB_RIM)
        if not self._midi_active:
            self._midi_active = True
            self.after(150, self._dim_led)

    def _dim_led(self):
        self._midi_led.itemconfig(self._led_oval, fill=DIMTEXT)
        self._midi_active = False

    # ── MIDI learn ───────────────────────────────────────────────────────────

    def _toggle_learn(self):
        if self._midi_learn:
            self._disarm_learn()
        else:
            self._midi_learn = True
            self._learn_btn.config(bg=LEARN_COL, fg=BG)
            self._midi_status.config(text="Right-click a knob to arm it")

    def _arm_learn(self, param_name: str):
        if not self._midi_learn:
            return
        if self._learn_target and self._learn_target in self._param_knobs:
            self._param_knobs[self._learn_target].disarm()
        self._learn_target = param_name
        if param_name in self._param_knobs:
            self._param_knobs[param_name].arm()
        self._midi_status.config(text=f"Move a CC to bind → {param_name}")

    def _disarm_learn(self):
        if self._learn_target and self._learn_target in self._param_knobs:
            self._param_knobs[self._learn_target].disarm()
        self._learn_target = None
        self._midi_learn   = False
        self._learn_btn.config(bg=ACCENT, fg=TEXT)
        self._midi_status.config(text="")

    # ── Voice management ─────────────────────────────────────────────────────

    def _make_cache_key(self, freq: float) -> tuple:
        p = self._params
        return (
            round(freq, 2),
            p["waveform"], p.get("osc2_wave","square"), round(p.get("osc_mix",0),2),
            round(p.get("attack",0.01),3), round(p.get("decay",0.1),3),
            round(p.get("sustain",0.8),2), round(p.get("release",0.3),3),
            p["filter_type"], round(p["filter_cutoff"]),
            round(p["lfo_rate"],1), round(p["lfo_depth"],2),
            round(p.get("chorus_detune",10),1), round(p.get("chorus_mix",0),2),
            round(p.get("drive",1),1),
            round(p.get("delay_time",0),2), round(p.get("delay_feedback",0),2),
            round(p["reverb"],2), round(p["volume"],2),
        )

    def _play_voice(self, note_id: str, freq: float, vel: float = 1.0):
        # Apply octave shift and pitch bend
        shift = self._params.get("octave_shift", 0)
        bend  = self._params.get("pitch_bend", 0.0)
        detune = 2 ** (self._params["vco_detune"] / 1200.0)
        eff_freq = freq * detune * (2 ** shift) * (2 ** (bend * 2 / 12.0))

        key = self._make_cache_key(eff_freq)
        if key not in self._synth_cache:
            if len(self._synth_cache) >= self._cache_max:
                self._synth_cache.popitem(last=False)
            self._synth_cache[key] = synthesize(eff_freq, self._params)

        sound   = self._synth_cache[key]
        channel = pygame.mixer.find_channel(True)
        if channel is None:
            return
        channel.set_volume(min(1.0, max(0.0, vel)))
        channel.play(sound)
        self._voices[note_id] = channel

    def _stop_voice(self, note_id: str, force: bool = False):
        if note_id not in self._voices:
            return
        if self._sustain_on and not force:
            self._sustained.add(note_id)
            return
        rel_ms = max(50, int(self._params.get("release", 0.3) * 1000))
        self._voices[note_id].fadeout(rel_ms)
        del self._voices[note_id]
        self._sustained.discard(note_id)

    def _set_sustain(self, on: bool):
        self._sustain_on = on
        if not on:
            for nid in list(self._sustained):
                if nid in self._voices:
                    rel_ms = max(50, int(self._params.get("release", 0.3) * 1000))
                    self._voices[nid].fadeout(rel_ms)
                    del self._voices[nid]
            self._sustained.clear()

    # ── Note on/off ──────────────────────────────────────────────────────────

    def _note_on(self, note_id: str, freq: float, vel: float = 1.0):
        if self._arp_active:
            existing = [nid for _, nid in self._arp_held]
            if note_id not in existing:
                self._arp_held.append((freq, note_id))
            if self._arp_after_id is None:
                self._arp_tick()
        else:
            self._play_voice(note_id, freq, vel)

    def _note_off(self, note_id: str):
        if self._arp_active:
            self._arp_held = [(f, nid) for f, nid in self._arp_held
                              if nid != note_id]
            if not self._arp_held:
                self._stop_voice("arp", force=True)
        else:
            self._stop_voice(note_id)

    def _key_pressed(self, name: str, octave: int, freq: float):
        note_id = f"{name}{octave}"
        self._note_on(note_id, freq)

    def _key_released(self, name: str, octave: int):
        self._note_off(f"{name}{octave}")

    # ── Arpeggiator ──────────────────────────────────────────────────────────

    def _toggle_arp(self):
        self._arp_active = not self._arp_active
        if self._arp_active:
            self._arp_btn.config(bg=KNOB_RIM, fg=TEXT, text="ON")
            self._arp_held  = []
            self._arp_index = 0
        else:
            self._arp_btn.config(bg=ACCENT, fg=DIMTEXT, text="OFF")
            self._arp_held = []
            self._stop_voice("arp", force=True)
            if self._arp_after_id:
                self.after_cancel(self._arp_after_id)
                self._arp_after_id = None

    def _get_arp_freq(self) -> float:
        if not self._arp_held:
            return 440.0
        freqs = [f for f, _ in self._arp_held]
        n = len(freqs)
        pat = self._params.get("arp_pattern", "UP")
        if pat == "UP":
            idx = self._arp_index % n
        elif pat == "DOWN":
            idx = (n - 1 - self._arp_index % n)
        elif pat == "UP-DN":
            cycle = max(1, 2 * (n - 1))
            pos = self._arp_index % cycle
            idx = pos if pos < n else cycle - pos
        else:  # RND
            idx = random.randint(0, n - 1)
        self._arp_index += 1
        return freqs[idx]

    def _arp_tick(self):
        if not self._arp_active or not self._arp_held:
            self._arp_after_id = None
            return
        self._stop_voice("arp", force=True)
        self._play_voice("arp", self._get_arp_freq(), 0.9)
        rate = max(40, int(self._params.get("arp_rate", 120)))
        interval = int(60000 / rate)
        self._arp_after_id = self.after(interval, self._arp_tick)

    # ── Octave shift ─────────────────────────────────────────────────────────

    def _shift_octave(self, delta: int):
        current = self._params.get("octave_shift", 0)
        new_val = max(-2, min(2, current + delta))
        self._params["octave_shift"] = new_val
        sign = "+" if new_val >= 0 else ""
        self._oct_label.config(text=f" {sign}{new_val} ")

    # ── Preset management ────────────────────────────────────────────────────

    def _load_user_presets(self) -> dict:
        try:
            with open(PRESET_FILE) as f:
                return json.load(f)
        except Exception:
            return {}

    def _save_user_presets(self, presets: dict):
        try:
            with open(PRESET_FILE, "w") as f:
                json.dump(presets, f, indent=2)
        except Exception as exc:
            messagebox.showerror("Save failed", str(exc))

    def _refresh_preset_list(self):
        user = self._load_user_presets()
        names = list(BUILTIN_PRESETS) + [n for n in user if n not in BUILTIN_PRESETS]
        self._preset_combo["values"] = names

    def _load_preset(self, name: str):
        user = self._load_user_presets()
        src  = {**BUILTIN_PRESETS, **user}
        if name not in src:
            return
        preset = src[name]
        self._params.update({k: v for k, v in preset.items()
                             if k in self._params})
        self._sync_ui()

    def _save_preset(self):
        name = simpledialog.askstring("Save Preset", "Preset name:",
                                      parent=self)
        if not name:
            return
        user = self._load_user_presets()
        snap = {k: self._params[k] for k in _default_params() if k in self._params}
        user[name] = snap
        self._save_user_presets(user)
        self._refresh_preset_list()
        self._preset_var.set(name)

    def _delete_preset(self):
        name = self._preset_var.get()
        if name in BUILTIN_PRESETS:
            messagebox.showwarning("Cannot delete", "Built-in presets cannot be deleted.")
            return
        user = self._load_user_presets()
        if name in user:
            del user[name]
            self._save_user_presets(user)
        self._refresh_preset_list()
        self._preset_var.set("Init")

    def _sync_ui(self):
        """Push _params values back into all widgets after a preset load."""
        for pname, knob in self._param_knobs.items():
            if pname in self._params:
                knob.set(self._params[pname])
        self._wave_sel.set_wave(self._params.get("waveform", "sine"))
        self._osc2_sel.set_wave(self._params.get("osc2_wave", "square"))
        self._filter_var.set(self._params.get("filter_type", "low"))
        self._arp_rate_var.set(int(self._params.get("arp_rate", 120)))
        self._arp_pat_var.set(self._params.get("arp_pattern", "UP"))
        shift = self._params.get("octave_shift", 0)
        sign  = "+" if shift >= 0 else ""
        self._oct_label.config(text=f" {sign}{shift} ")

    # ── Param setters ────────────────────────────────────────────────────────

    def _set(self, key, value):
        self._params[key] = value

    def _filter_changed(self):
        self._params["filter_type"] = self._filter_var.get()

    # ── Cleanup ──────────────────────────────────────────────────────────────

    def destroy(self):
        if self._arp_after_id:
            try: self.after_cancel(self._arp_after_id)
            except Exception: pass
        if self._midi_port:
            try: self._midi_port.close()
            except Exception: pass
        super().destroy()


# ── Entry point ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app = MiniSynth()
    app.mainloop()
