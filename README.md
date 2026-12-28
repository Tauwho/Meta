# Meta engine

Short cartoons (5-18 seconds) for two Vietnamese Threads accounts, drawn by our own code: @goycoon (home, food, family, sleep, a cat) and @comtumb (work, class, talking gadgets). A scheduled Claude Code task (on a Claude subscription, no API key) writes storyboards, reviews them, renders them and publishes through the official Threads API.

```
themes (VN news RSS) + season + past numbers + topics already used here, on the other account and on TikTok
  -> write   (agent job: N storyboards in the formats of config/meta.yaml; every claim needs a source)
  -> review  (agent job: whose topic, hard rules, facts, does the joke land; pass / fix / reject)
  -> `meta cards` (renders each storyboard to MP4 and hosts it; the cloud has no ffmpeg or fonts)
  -> pending -> `meta approve` (only while publish.require_approval is true)
  -> approved -> `meta publish` (posting window, gap, expiry) -> video post (or text / card)
     (media pushed to the public Tauwho/meta-media repo, cloned at ./media) -> first reply
     every post carries a Threads `topic_tag` (topic feed reach)
  -> `meta track` (numbers frozen at 48 h, followers per day) -> compared by format -> fed back into the next write job
```

## Setup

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
| `meta queue` | drafts, pending and approved posts with their text and sources |
| `meta approve <id...>\|all`, `meta reject <id...>` | your gate |
| `meta publish [--dry-run]` | at most one due post per active account |
| `meta cards` | render and host the videos and cards of queued posts |
| `meta preview [id...] --out DIR` | render them locally only, to look at |
| `meta track` | pull insights for posts from the last 14 days, and follower counts |
| `meta replies [A\|B]` | real replies nobody has answered yet (prints only; you answer by hand) |
| `meta status` | counts by state |
| `meta ig-auth / ig-refresh A\|B` | Instagram tokens; the same cartoons then go out as Reels too. Setup: [docs/INSTAGRAM.md](docs/INSTAGRAM.md) |
| `meta auth / whoami / refresh / recent A\|B` | Threads tokens (refresh before 60 days); `recent` lists the latest live posts |
| `meta clear <id> poll\|card\|topic_tag\|quote_post_id` | drop a feature the API rejects from a queued post |

## Files

| Path | What |
|---|---|
| `config/meta.yaml` | accounts + personas, cadence, approval switch, review threshold, trend feeds |
| `prompts/` | `system.md` (voice + hard rules), `write.md`, `review.md` |
| `prompts/examples/`, `samples/` | one teaching example per format; three finished samples per format |
| `src/meta_engine/video.py` | the cartoon renderer: characters, places, moods, moves, sound, storyboard checks |
| `src/meta_engine/metrics.py` | fair numbers: same age for every post, our own reply removed |
| `src/meta_engine/card.py`, `media.py` | text-card renderer (4:5, Segoe UI) and public hosting via `media/` |
| `data/posts.jsonl` | every post with state, sources, review, Threads ids and insights |
| `docs/POLICY.md` | what the engine must never post, and why |
| `.env` | app id/secret and per-account tokens (gitignored) |
