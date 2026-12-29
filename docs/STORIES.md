# Narrated 3D stories

Since 30 December 2026 (owner, after watching two samples) Threads and Instagram get stories of 28-60 seconds: one narrator, our flat ink characters, 3D rooms built and lit in Blender. The short 2D cartoons are switched off (`share: 0` in `config/meta.yaml`), not removed.

| Step | File | What happens |
|---|---|---|
| Rules, timing, places, camera | `story.py` | checks a storyboard, turns it into metres and seconds; plain Python |
| Narrator | `story_voice.py` | the TikTok engine's voice, run by its own Python; a sentence is recorded up to 5 times and the clearest is kept |
| Characters and things | `story_make.py`, `draw.py`, `props.py` | flat drawings, 15 a second, mouths from the recording |
| Rooms and film | `story_scene.py` | runs inside Blender: nine places, day and night, two palettes; real light, shadow and depth |
| Sound, captions, file | `story_make.py`, `sound.py` | music and effects are computed; captions follow the words |
| Gate | `quality.check_story` | loudness, peaks, every sentence understood in the finished mix, no black or frozen picture |

- One second of film takes about 55 seconds on the laptop, so a story takes 30-55 minutes. `stories.minutes` stops `meta cards` from starting one it cannot finish; one that was cut off goes on where it stopped (`model-cache/stories/`).
- `meta preview --stills <id>` makes a rough sheet in 1-3 minutes.
- A new place is a function in `story_scene.py` (`ROOMS`) and a line in `story.PLACES`; a new thing is a drawing in `props.py`.

## Licences

- Voices: VieNeu-TTS v3 Turbo, Apache-2.0, presets Kim Thanh (A) and Đức Trí (B), on this machine.
- Blender 5.3 (GPL) is a tool; what it renders is ours. The idea of flat characters in small 3D sets is a known 2.5D method; all code, rooms and drawings here are our own, no downloaded models or textures.
