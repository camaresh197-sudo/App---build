# Audio Bus Architecture - Hula Vaquero: Sky Ride

## Overview
Six top-level buses plus eleven menu group buses, each optimized for its content type. Hierarchical routing ensures proper gain staging and effect processing.

## Bus Hierarchy

```
Master (+6 dB into a Hard Limiter @ -0.5dB)
├── Music (Game/Title/Victory music; DC blocker first)
│   └── M_Drums, M_Hat, M_Shaker, M_Bass, M_Gtr, M_Brass, M_Strings, M_Choir,
│       M_Accordion, M_Pad, M_Bell (title song only: pan, high-pass, room per group)
├── SFX (Sound effects)
├── Vox (Sung vocals)
├── VoxGrunt (Ad-lib grunts/reactions)
├── Dialogue (Spoken cutscene lines, VoiceManager)
└── Cutscene (Per-scene audio beds)
```

## Detailed Bus Specifications

### 1. MASTER BUS
**Purpose:** Final output control and safety limiting  
**Effects:**
- Hard Limiter: `pre_gain_db` = `MASTER_GAIN_DB` (+6 dB), -0.5dB ceiling

**Why +6 dB (Wren v29):** measured headless at music/sfx 8 over 30 s, the songs sat at about -29 dBFS RMS with peaks of -6 to -13 dBFS, and the limiter never engaged. After: menu -23.2, game -23.3, victory -22.5 dBFS RMS; gameplay with SFX peaks at -0.5 (the limiter catches it).

**Usage:** All audio routes through master  
**Volume Control:** `Save.data.opt.music` sets Music/Vox/VoxGrunt (each ×0.7, muted at 0) and the Cutscene beds (0 dB at the default 8, muted at 0); `Save.data.opt.sfx` sets SFX, via `set_volumes()`. Dialogue is not touched.

---

### 2. MUSIC BUS
**Purpose:** Game soundtrack, title music, victory themes  
**Character:** Warm, immersive, reverberant  
**Effects:**
- High-pass 18 Hz, 12 dB/oct (DC blocker): all 42 pad samples carry a DC offset of 0.8-0.9 × their RMS; it reached the master as 0.0039 DC in the victory song
- Compressor: -20dB threshold, 2:1 ratio, 50ms attack, 300ms release (smooth level control)
- Reverb: 0.55 room size, 0.5 damping, 16% wet (musical ambience)

**Tracks:** `game`, `menu` (title theme), `victory`, and the `c_*` cutscene tracks (`start_music()` in `sound.gd`)  
**Boost:** 1.15x for game, 1.8x for the menu/title track, `VICTORY_BOOST` 0.3x for victory (0.6 left victory 6 dB louder than the other two songs)

---

### 3. SFX BUS  
**Purpose:** Gameplay sound effects (hits, pops, coins, etc.)  
**Character:** Tight, punchy, clean  
**Effects:**
- Compressor: -15dB threshold, 4:1 ratio, 10ms attack, 200ms release, +2dB makeup gain (aggressive taming of transients)

**Sounds:** shoot, hit, pop, coin, click, hurt, beat, power, etc.  
**Routing:** Direct from SFX system (no reverb)

---

### 4. VOX BUS
**Purpose:** Sung vocal performances (game songs)
**Character:** Clear and dry — the clips already carry their own ensemble; space here reads as echo
**Effects:**
- Compressor: -10dB threshold, 1.5:1 ratio, 12ms attack, 180ms release (preserves dynamics)
- Reverb: 0.3 room size, 0.75 damping, 5% wet (near-dry; 15% + 0.5 room made the rendered vocal doubles read as a slap/echo)

**Content:** Mariachi vocals, choir lines (vox/*.ogg samples)  
**Boost:** Same as Music (1.15x game, 1.8x title, 0.3x victory)

---

### 5. VOXGRUNT BUS
**Purpose:** Ad-lib reactions, grunts, ad-libs during gameplay  
**Character:** Separated from main vocals to prevent ducking issues  
**Effects:**
- Compressor: -4dB threshold, 2.5:1 ratio, 5ms attack, 120ms release (keeps peaks controlled)
- Reverb: 0.3 room size, 0.75 damping, 4% wet (matches Vox, near-dry)

**Content:** Character reactions, ad-libs  
**Boost:** Same as Music/Vox

---

### 6. DIALOGUE BUS
**Purpose:** Spoken cutscene lines (`VoiceManager`, speakers hero, baron, abuela, kid, guitar, chorus).
**Why its own bus (Wren v29):** dialogue used to play on Vox, so the music slider at 0 muted every spoken line.
**Effects:** same as Vox (compressor -10dB, 1.5:1; room 0.3, 5% wet).
**Level:** fixed at -5.04 dB, which is Vox's level at the default music setting; no slider touches it.

---

### 7. CUTSCENE BUS
**Purpose:** Per-scene audio beds (`audio_file` in `data/cutscene_config.json`), played by `play_cutscene_audio()`. Follows the music slider (0 dB at 8, muted at 0). Spoken dialogue is on the Dialogue bus.  
**Character:** Clean, tight  
**Effects:**
- Compressor: -18dB threshold, 3:1 ratio, 15ms attack, 200ms release, +1dB makeup gain (consistent dialogue levels)
- Reverb: 0.2 room size, 0.8 damping, 5% wet (minimal echo, focus on clarity)

**Content:** `audio/cutscene_*.ogg` (20 files, ~1.3 MB)
**Dialogue:** clips in `audio/voice/<speaker>/` (see `VOICE_SETUP.md`), on the Dialogue bus.

---

### Removed (Wren v29): Ambient and UI
Both were created with effects but nothing ever routed to them. Re-add them in `_buses()` when something plays there.

---

## Gain Staging

**Reference Levels:**
- -6dB to -3dB: Peaks during normal gameplay
- -3dB to 0dB: Rare peaks (dialogue peaks, big explosions)
- 0dB: Master limiting ceiling at -0.5dB

**Measuring:** average levels are not recorded here. Run the harness `mix` mode
(see `AGENTS.md`) to print peak/RMS/crest and bus levels for a track.

---

## Usage Examples

### Playing Music
```gdscript
snd.start_music("game")  # Routes to Music bus
```

### Playing SFX
```gdscript
snd.sfx("pop", 1.0)  # Routes to SFX bus
```

### Playing Cutscene Audio
```gdscript
snd.play_cutscene_audio("res://audio/cutscene_c_fiesta.ogg")  # Routes to Cutscene bus
```

### Setting Volumes
```gdscript
snd.set_volumes(music_level, sfx_level)  # 0-10 scale
# Sets Music/Vox/VoxGrunt (x0.7) and Cutscene (/0.8) from music_level, SFX from sfx_level
# Dialogue is not touched
```

---

## Performance Notes

**Effects:** 1 limiter (Master), 1 high-pass (Music), 6 compressors and 5 reverbs on the
top-level buses (reverbs: Music, Vox, VoxGrunt, Dialogue, Cutscene), plus the menu groups'
high-passes, pans, wideners and 5 reverbs. CPU cost has not been measured.

**Memory:**
- Cutscene audio: ~1.3 MB (20 OGG files)
- Voice pool: 64 simultaneous voices (`NVOICE`; the last is reserved for the sung vox clip)
- Effect chains: Minimal overhead

---

## Future Enhancements

- [ ] Dynamic ducking (dialogue ducks music automatically)
- [ ] Parametric EQ per bus for tone shaping
- [ ] Sidechain compression (drums punch through mix)
- [ ] Send/Return auxiliary buses for shared effects
- [ ] Real-time analyzer for gain metering UI
- [ ] Voice/music crossfade during story moments
- [ ] Surround sound panning for 3D cutscenes

---

## Troubleshooting

**No Audio:** Check `have` flag in sound.gd (audio pack must be loaded)  
**Audio Too Quiet:** Adjust bus volume with `set_volumes()` or check Save.data.opt settings  
**Audio Distorted:** Master limiter is engaged; check mix levels  
**Echo/Reverb Excessive:** Reduce reverb wet percentage on problematic bus  
**Dialogue Unclear:** dialogue plays on the Dialogue bus; check its compressor (−10 dB, 1.5:1)
