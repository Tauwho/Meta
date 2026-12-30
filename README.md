# Meta engine

**Start here:** posting times and roles are in [docs/WORKFLOW.md](docs/WORKFLOW.md); your own tasks, step by step, in [docs/TASKS.md](docs/TASKS.md).

Narrated 3D stories (28-60 seconds, [docs/STORIES.md](docs/STORIES.md)) for two Vietnamese Threads accounts, drawn, filmed and mixed by our own code on one laptop: @goycoon (home, food, family, sleep, a cat) and @comtumb (work, class, talking gadgets). A scheduled Claude Code task (on a Claude subscription, no API key) writes storyboards, reviews them, renders them and publishes through the official Threads and Instagram APIs. The two Facebook Pages get short film reviews ([docs/FACEBOOK_RUN.md](docs/FACEBOOK_RUN.md)).

```
themes (VN news RSS) + season + past numbers + topics already used here, on the other account and on TikTok
  -> write   (agent job: N storyboards in the formats of config/meta.yaml; every claim needs a source)
  -> review  (agent job: whose topic, hard rules, facts, does the joke land; pass / fix / reject)
  -> `meta cards` (records the voices, renders, mixes, checks and hosts each video; a refused one goes back to review)
  -> pending -> `meta approve` (only while publish.require_approval is true)
  -> approved -> `meta publish` (posting window, gap, expiry) -> video post (or text / card)
     (media pushed to the public Tauwho/meta-media repo, cloned at ./media) -> first reply
     every post carries a Threads `topic_tag` (topic feed reach)
  -> `meta track` (numbers frozen at 48 h, followers per day) -> compared by format -> fed back into the next write job
```

## Setup

On Linux one script installs everything, the voices included (about 12 GB, no sudo; the narrator is recorded by the TikTok engine in `../TikTok`; needs 11 GB of memory once and 7 GB in a run): `bash scripts/setup-linux.sh`. By hand:

```powershell
python -m venv .venv; .venv\Scripts\python -m pip install -e ".[dev]"
git clone https://github.com/Tauwho/meta-media.git media   # public image hosting for cards
.venv\Scripts\meta auth A      # one-time per account; see docs/RESEARCH.md for the Meta app
.venv\Scripts\pytest
```

## Commands

| Command | What |
|---|---|
| `meta trends` | today's trend signals |
| `meta agent next / submit <id> / abandon <id>` | job protocol for the scheduled Claude session (`docs/AGENT_RUN.md`) |
| `meta ideas [board.csv]`, `meta scores` | take over the ideas people approved; list the AI reviewer's scorecards |
| `meta queue` | drafts, pending and approved posts with their text and sources |
| `meta approve <id...>\|all`, `meta reject <id...>` | your gate |
| `meta publish [--dry-run]` | at most one due post per active account |
| `meta cards` | render, check and host the videos and cards of queued posts |
| `meta preview [id...] --out DIR [--stills]` | render them locally only, to look at; `--stills` makes one sheet of pictures per video in seconds |
| `meta track` | pull insights for posts from the last 14 days, and follower counts |
| `meta replies [A\|B]` | real replies nobody has answered yet (prints only; you answer by hand) |
| `meta status` | counts by state |
| `meta ig-auth / ig-refresh A\|B` | Instagram tokens; the same cartoons then go out as Reels too. Setup: [docs/INSTAGRAM.md](docs/INSTAGRAM.md) |
| `meta fb-auth A\|B`, `meta fb-check` | connect an account to its Facebook Page, and check it; setup: [docs/FACEBOOK.md](docs/FACEBOOK.md) |
| `meta film list`, `meta film check <key>`, `meta film post <key>` | film reviews for the Facebook Pages: [docs/FACEBOOK_RUN.md](docs/FACEBOOK_RUN.md) |
| `meta auth / whoami / refresh / recent A\|B` | Threads tokens (refresh before 60 days); `recent` lists the latest live posts |
| `meta clear <id> poll\|card\|topic_tag\|quote_post_id` | drop a feature the API rejects from a queued post |

## Files

| Path | What |
|---|---|
| `config/meta.yaml` | accounts + personas, cadence, approval switch, review threshold, trend feeds |
| `prompts/` | `system.md` (voice + hard rules), `write.md`, `review.md` |
| `prompts/examples/`, `samples/` | one teaching example per format; two finished samples per format |
| `src/meta_engine/story.py`, `story_make.py`, `story_scene.py`, `story_voice.py` | the narrated stories: rules and timing, maker, Blender scenes, narrator |
| `src/meta_engine/video.py` | the older 2D cartoons, switched off: the storyboard: its rules, its timing (from the real length of each spoken line), the render |
| `src/meta_engine/stage.py`, `draw.py`, `props.py` | camera, acting, words on screen; characters and rooms; drawn things |
| `src/meta_engine/voice.py`, `voice_worker.py` | the cast (`VOICES`), recording and checking each line; the worker runs in `.venv-voice` |
| `src/meta_engine/sound.py` | music moods, effects, mix and master, all computed |
| `src/meta_engine/quality.py` | the gate: loudness, peaks, every line heard back from the mix, safe zone, first picture, stillness |
| `src/meta_engine/metrics.py` | fair numbers: same age for every post, our own reply removed |
| `src/meta_engine/card.py`, `media.py` | text-card renderer (4:5, Segoe UI) and public hosting via `media/` |
| `data/posts.jsonl` | every post with state, sources, review, Threads ids and insights |
| `docs/WORKFLOW.md`, `docs/TASKS.md`, `docs/SCORECARD.md` | schedule and roles, when to stop a post; each person's tasks; how a video is scored |
| `docs/POLICY.md` | what the engine must never post, and why |
| `.env` | app id/secret and per-account tokens (gitignored) |
