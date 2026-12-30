# Agent run (scheduled Claude Code task)

No API key. The scheduled session *is* the model; the `meta` CLI decides what to do and validates every output.

## Procedure

Runs **once a day at 22:00** (Vietnam time). It tops each account's queue up to 4 posts (2 days: `take` posts live 5 days and news 36h, and the publisher sends whichever expires soonest first, so a missed daily run does not leave the feed empty); the GitHub Actions workflow `.github/workflows/publish.yml` runs as a self-chaining loop (each run queues the next, publishes, waits ~55 min) and publishes 2 posts a day per account, one in each window of `cadence.slots_vn` (`meta publish`, no model). Cartoons made before `cadence.finish_first` go out first, about every 5 hours, whatever the windows say; the repo is public so this costs no Actions minutes and commits only `data/events.jsonl`.

Work in `C:\Data\Singapore\SMU\Meta`. CLI: `.venv\Scripts\meta.exe` (if missing: `python -m venv .venv` then `.venv\Scripts\python -m pip install -e .`).

On Linux: work in the folder this repo is cloned in, CLI `.venv/bin/meta`, and read every `.venv\Scripts\python` below as `.venv/bin/python`. `scripts/setup-linux.sh` installs everything.

1. `git pull --rebase --autostash`, then `meta track` (if it fails with a token error, see Self-healing and continue).
2. Check the cloud publisher: `gh run list --workflow publish -L 6`. If recent runs failed, `gh run view <id> --log-failed`, and look in `data/events.jsonl` for `last_error` entries; fix with **Self-healing** below. If no run is in progress or queued and none started in the last 2 hours, the chain broke: restart it with `gh workflow run publish.yml` (the gap check makes an extra run safe).
3. Loop until `meta agent next` says done, at most **30 jobs** (usually 1 write + 1 review job per account):
   1. `meta agent next` -> JSON ticket. If `"done": true`, stop the loop.
   2. Read `system_file` and adopt it as your instructions for this job. Read `prompt_file`: that is the task.
   3. Research with WebSearch/WebFetch. Open the sources you cite; never cite a page you did not read.
   4. Write **only** the JSON object to `output_file` with the Write tool. No preamble, no code fence.
   5. `meta agent submit <job_id>`. If it fails, read the error, fix `output_file`, submit again (max 2 retries). Still failing: `meta agent abandon <job_id>`, note it, continue.
4. `meta cards` records, films, checks and hosts the queued stories (`docs/STORIES.md`): 30 to 55 minutes each. Run it in the background and wait for it, up to 4 hours; nothing else heavy may run meanwhile. It starts no story it cannot finish within `stories.minutes`; `out of time ... left for the next run` is normal and not an error. The cloud publisher only sends a video with a passed check, so never leave this step out.
   - `refused:` in the output (exit code 1) names each video that failed and why. A refused post is a draft again: go back to step 3, whose review job shows the reason, fix the storyboard there, then run `meta cards` once more. A second refusal drops the post for good; the next write job replaces it.
   - Then watch one new video per account: `ffmpeg -i media/<A|B>/<post id>.mp4 -vf "fps=1,scale=216:-1,tile=10x6" -frames:v 1 preview/<post id>.png` and read the picture. Something overlaps, is cut off or makes no sense: `meta reject <id>`, and say so in the report.
5. `meta keepalive` (every run: refreshes any token last refreshed 6+ days ago, then pushes the secrets, so the 60-day tokens never expire in the cloud even if the laptop slept through several days).
6. `meta status`.
7. Commit and push: `git add data/posts.jsonl data/events.jsonl data/followers.jsonl`, and `data/ideas.jsonl` when it exists, `git commit -m "agent run <date>: <what happened>"`, `git pull --rebase --autostash`, `git push`. No AI co-author trailer. Push before you finish: the cloud publisher only sees what is pushed.
8. `meta replies` lists replies from real people that nobody has answered. Print them in the final message for the owner to answer by hand; never answer them yourself.
9. Final message: jobs done, posts queued per account, how many of the new posts came from an idea a person chose (`idea_by`), cloud publisher health (last runs ok/failed, posts published since yesterday), anything abandoned or failing, and every self-healing fix you made (what failed, what you did, whether it worked).

Do not run `meta publish` yourself except to fix a stuck post under Self-healing; the cloud publisher owns publishing.

## Self-healing

Fix what you can inside this run, then report it. Work down this table; at most 2 attempts per problem, then stop and report.

**Golden rule before any publish retry:** run `meta recent <A|B>` and check the post is not already live (same text in the last few posts). If it is live, never publish it again: report it instead (the user decides how to record it).

| Error (from `meta publish`, `track`, `agent`, git) | Fix |
|---|---|
| `Invalid parameter` on publish of a post with a `poll`, `topic_tag`, `quote_post_id` or `card` | `meta clear <post id> <that field>` (start with `poll`, then `quote_post_id`, then `topic_tag`, then `card`), then `meta publish --now`. One field per attempt. |
| `requested resource does not exist`, `timed out`, `Please retry`, HTTP 5xx, `temporarily unavailable` | Transient on Meta's side. `meta recent <slot>` (golden rule), wait 60s, `meta publish --now` once. |
| Rate limit (`limit`, `too many calls`, code 4/17/32/613) | Do not retry; the next hourly run publishes it. Report. |
| Token error (`Error validating access token`, `Session has expired`, `OAuthException` code 190), here or in the cloud logs | `meta refresh <slot>`, `meta push-secrets`, then retry the failed step once (cloud: `gh workflow run publish`). If refresh fails too, report "user must run `meta auth <slot>`" and continue with the other account. |
| Permission error (`does not have permission`, code 10/200) on an optional feature | `meta clear` that feature from the post and publish; report which permission is missing. |
| `Instagram failed for ...` in the cloud log | Threads is unaffected; never resend by hand. Token error: report "user must run `meta ig-auth <slot>`". Anything else: report it, the engine retries three times on its own. |
| Card hosting fails (git error in `media/`, image URL never serves) | `git -C media pull --rebase --autostash` and retry once; still failing: `meta clear <post id> card` and publish as text. |
| Video hosting fails | Same `git -C media pull` retry once. Still failing: leave the post queued (the publisher skips it), report it. Never publish a video post as plain text. |
| `the voices are not installed`, `the voice worker stopped`, `voice failed` | `free -m` first: with under 7 GB available the TikTok run next door is probably still rendering; wait until it is done. Then `bash scripts/setup-linux.sh` and `meta cards` once more; `model-cache/voice.log` has the reason. Never delete `model-cache/voices/`. Still failing: report it. The queue waits; never work around it with a silent video. |
| `Blender is missing` or `Blender failed` | `bash scripts/setup-linux.sh`, then `meta cards` once more; it goes on where it stopped. `blender.log` lies next to the pictures in `model-cache/stories/<id>/`. Still failing: report it. |
| `voice failed: the narrator belongs to the TikTok engine` | The narrator is recorded with `../TikTok/.venv-studio`; if it is missing, report that the TikTok setup has to be run. |
| `refused:` from `meta cards` | Not a bug: step 4. Never edit `quality.py` or its limits to let a video through. |
| `note: no Instagram watch time or skip rate` from `meta track` | Nothing to fix here. Mention once in the report that the owner has to add the permission `instagram_manage_insights` (`docs/INSTAGRAM.md`). |
| `Threads container ERROR` or `not ready` on a post with a video | Open its `video_url` with `curl -sI`: it must answer 200 and `video/mp4`. If not, delete nothing; run `meta clear <id> video_url`, then `meta cards`, then `meta publish --now` once. |
| `git push` rejected | `git pull --rebase --autostash`, then push again (`data/events.jsonl` merges by union, never edit it by hand). Merge conflict in `data/posts.jsonl`: keep both sides' records (union by `id`; for the same id keep the one with the later state, published > approved), never drop a published record. |
| `meta agent submit` keeps failing validation | Covered in step 2.5. |
| Python traceback from the `meta` CLI itself (a code bug, not an API error) | You may fix the bug: smallest change in `src/meta_engine/` only, add or update a test in `tests/`, `.venv\Scripts\python -m pytest -q` must pass, then commit it **separately** (`fix: <what>`, no AI trailer) and rerun the failed step. If you cannot make tests pass, `git checkout -- src tests` and report. |

Never, even to fix an error: delete or edit published posts, change `config/`, `prompts/` or `docs/POLICY.md`, flip `require_approval`, touch `.env` other than through `meta refresh`, or bypass validation by editing `data/posts.jsonl` by hand (use `meta clear`).

## Rules

- Post text is Vietnamese publication copy for real readers. Any terse chat style you use with the user does not apply to it; follow `system_file` exactly.
- Never edit `config/`, `prompts/` or `.env` during a run, nor code except a bug fix under Self-healing, never approve posts yourself (`meta approve` is the user's), and never post, reply, like or follow on Threads outside `meta publish`.
