# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Running the app

```bash
python3 minisynth.py
```

No build step. The window opens immediately.

## Dependencies

```bash
pip install -r requirements.txt
```

Packages: `numpy`, `scipy`, `pygame`, `mido`, `python-rtmidi`. `tkinter` comes with Python (Homebrew Python needs `brew install python-tk`; Ubuntu needs `sudo apt install python3-tk`). On Linux, `python-rtmidi` requires `libasound2-dev libjack-jackd2-dev` before pip install.

MIDI is optional — the app launches fully without `mido`/`python-rtmidi`; the MIDI bar shows an install prompt instead.

## Architecture

Everything lives in `minisynth.py` — no modules, no config files.

**Execution flow:**
1. `pygame.mixer` is initialised at module level (`set_num_channels(16)` for polyphony).
2. `MiniSynth(tk.Tk).__init__` builds `_params`, voice/MIDI/arp state, calls `_build_ui()`, then `_start_midi_poll()`.
3. `mainloop()` runs the Tk event loop.

**Synthesis pipeline** (pure functions, no state):
```
_generate_wave (OSC1 + OSC2 mix)
  → chorus (detuned copy + 13 ms offset)
  → distortion (tanh waveshaping)
  → _apply_lfo
  → _apply_filter
  → ADSR envelope
  → _apply_delay (comb echo)
  → _apply_reverb (comb filter)
  → pygame.mixer.Sound
```
`synthesize()` is called lazily and cached in `MiniSynth._synth_cache` (an `OrderedDict` capped at 80 entries). The cache key is a tuple of all synthesis-relevant params rounded to avoid float noise. Because the key includes params, `_set()` does **not** need to clear the cache — stale entries age out when the cap is hit.

**Voice management (polyphony):**
- `_voices: dict[note_id, pygame.mixer.Channel]` — active voices.
- `_play_voice(note_id, freq, vel)` — resolves effective frequency (detune + octave shift + pitch bend), fetches/synthesizes sound, calls `pygame.mixer.find_channel(True)` (force-steals oldest if all busy).
- `_stop_voice(note_id, force)` — fades out with release time; if sustain pedal is on and `force=False`, adds to `_sustained` set instead.
- Note IDs: mouse keys use `"C4"` style strings; MIDI notes use `"m60"` style; arp uses `"arp"`.

**Arpeggiator:**
- `_arp_held: list[(freq, note_id)]` — currently held notes fed into the arp.
- `_arp_tick()` schedules itself via `self.after(interval_ms)`. On each tick it calls `_stop_voice("arp", force=True)` then `_play_voice("arp", ...)`.
- Patterns: UP, DOWN, UP-DN (bounce), RND.

**MIDI threading model — critical constraint:**
- `_midi_callback` runs on the rtmidi C++ thread. It must **only** call `self._midi_queue.put(...)`.
- `_poll_midi_queue` drains the queue every 10 ms via `self.after(10, ...)` on the Tk main thread.
- All widget updates and voice calls happen in `_dispatch_midi` (Tk thread only).

**MIDI learn:**
- User clicks LEARN button → `_midi_learn = True`.
- User right-clicks a Knob → `_arm_learn(param_name)` arms it (orange ring).
- Next CC message received in `_handle_cc` binds `MIDI_CC_MAP[cc] = param_name` and disarms.

**Presets:**
- Built-in presets defined in `BUILTIN_PRESETS` dict (module level).
- User presets saved to `~/.minisynth_presets.json`.
- `_load_preset(name)` merges into `_params` then calls `_sync_ui()` to push values to all widgets.
- `_param_knobs: dict[param_name, Knob]` — registry used by `_sync_ui()` and CC handler to update knobs programmatically.

**Colour palette** — module-level constants (`BG`, `PANEL`, `ACCENT`, `KNOB_RIM`, etc.). Change there to retheme.

## Key parameters

`MiniSynth._params` — all synthesis/performance state:

| Key | Range | Notes |
|---|---|---|
| `waveform` / `osc2_wave` | `"sine"` / `"square"` / `"sawtooth"` | OSC 1 and 2 waveforms |
| `osc_mix` | 0.0–1.0 | Blend OSC1→OSC2 |
| `volume` | 0.0–1.0 | Master level |
| `vco_detune` | −50–+50 cents | Applied in `_play_voice` |
| `attack` / `decay` / `sustain` / `release` | 0.001–3 s / 0–1 / s | Full ADSR |
| `lfo_rate` / `lfo_depth` | 0.1–20 Hz / 0–1 | Amplitude LFO |
| `filter_type` | `"low"` / `"high"` / `"none"` | |
| `filter_cutoff` | 20–20000 Hz | |
| `chorus_detune` / `chorus_mix` | 0–50 cents / 0–1 | Detuned copy + 13 ms |
| `drive` | 1–20 | tanh saturation pre-filter |
| `delay_time` / `delay_feedback` | 0.01–1 s / 0–0.9 | Comb echo |
| `reverb` | 0.0–1.0 | |
| `arp_rate` | 40–300 BPM | |
| `arp_pattern` | `"UP"` / `"DOWN"` / `"UP-DN"` / `"RND"` | |
| `octave_shift` | −2–+2 | Multiplies freq by 2^shift |
| `pitch_bend` | −1.0–+1.0 | Norm; ×2 semitones in `_play_voice` |
