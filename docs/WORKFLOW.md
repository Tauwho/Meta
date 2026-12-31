# How the content is decided

People choose the ideas and score a small weekly sample. The AI drafts and checks every post. Nobody scores videos from ideas they chose, except two shared ones a week that both score, to compare. **No post waits for an answer from the team** (owner, 30 December 2026): not on Threads, Instagram or Facebook.

## Schedule

Last checked: 31 December 2026. Vietnam time.

| What | When | Decided in |
|---|---|---|
| Threads, @goycoon and @comtumb: 2 posts a day each | One between 05:00 and 08:00, one between 12:00 and 14:00 | `cadence.slots_vn` in `config/meta.yaml` |
| Instagram, the same two accounts: the same videos as Reels | Right after Threads | `instagram` in `config/meta.yaml` |
| Facebook, the Goycoon and Comtumb Pages: 1 film review a day each | 12:00 | `facebook.post_at` in `config/meta.yaml`; Facebook publishes it by itself |
| The team's AI agents write and check the scripts | Once a day for each engine, from 31 December 2026 | `team/` in the private repo Tauwho/TikTok |
| Run that makes the Threads and Instagram stories | 22:00, every day | Scheduled task `threads-engine` on dngvmnh's laptop; what it does: [SCHEDULED_RUN.md](SCHEDULED_RUN.md) |
| Run that makes and schedules the film reviews | 13:00, every day | Scheduled task `facebook-engine`; what it does: [FACEBOOK_RUN.md](FACEBOOK_RUN.md) |

Threads and Instagram are published from GitHub ([publish.yml](../.github/workflows/publish.yml)), so they go out while the laptop is off. Cartoons made before 29 December 2026, 18:00 go out first, 4.5 hours apart and outside these windows; when an account has none left it keeps to the windows (`cadence.finish_first`). The runs start only while the laptop is awake and the Claude app is open. What is waiting now: `meta queue` and `meta film list`.

## Who does what

| Who | Owns | Does not own |
|---|---|---|
| **dngvmnh** | The engines, the laptop, accounts and keys; rendering and posting; every stop; the yes to a film and its rights record; bringing the chosen ideas to the engines; the weekly sample and numbers | Choosing the content, scoring it |
| **Dat** (`phatdat220707`) | TikTok: ideas, first lines, writing rules. YouTube: topics, scripts, facts, titles, comments. Scores the Threads sample and the YouTube videos | Scoring TikTok, rendering, posting |
| **Nhan** (`NhanVoNguynThnh`) | Threads and Instagram: ideas. YouTube: pictures, thumbnails, the choice of title and thumbnail pair, reading the script. Scores the TikTok sample and the YouTube videos | Scoring Threads, rendering, posting |
| **baofrovn** | Role not decided yet | |
| **AI runs** on the laptop | Drafts, a separate check of every script, rendering, scheduling, the report | A person's choice, score or stop |

What each person has to do, step by step: [TASKS.md](TASKS.md).

## From 31 December 2026: the team's AI agents

Owner, 30 December 2026: Nhan's agent writes the scripts for Threads, Instagram and Facebook once a day, Dat's agent checks them, and the runs take over what passed by themselves. It starts with one study of what people watch on each platform; the report is due on 15 January. Until the new scripts are there, the engine uses what is already made and its own ideas, as before. They replace steps 1 and 2 below. The weekly sample stays: only people can say whether something is funny. Everything about it: `team/README.md` in the private repo Tauwho/TikTok.

## The week

1. **Monday before 16:00, Nhan:** says Yes or No to the Threads ideas on the team's board, and may write a better first line ([M1](TASKS.md#m1-choose-the-threads-ideas)).
2. **Monday before 17:30, dngvmnh:** exports the board's ideas as CSV, then `meta ideas <file.csv>`, commits `data/ideas.jsonl`, pushes. An idea in a format that is switched off is told in the account's live one. Only the ID, account, format, season, idea and first line are copied, because this repo is public.
3. **Every day** the run writes the approved ideas first, then uses `prompts/ideas/` and its own. If nobody chose anything, it works as before.
4. **Sample.** dngvmnh picks it on Sunday; on Monday before 16:00 Dat scores 7 videos, and Dat and Nhan both score one shared one, with `docs/SCORECARD.md`, without looking at the numbers first: the best, the worst and the rest at random, every format included. `meta scores` lists the AI's own scorecards for the last 7 days.
5. **Learn.** One thing to repeat, one to stop, one to test. The next ideas follow it.

## Stop a post

Anybody on the team asks for it; dngvmnh does it ([M3](TASKS.md#m3-stop-a-post-on-threads-instagram-or-facebook)). `meta reject <id>`, then commit and push: the publisher only sees what is pushed. If it is already public, `meta delete <id>` removes it for good, and the Instagram copy has to be deleted in the app. Do it for any of these:

1. A wrong, invented or unsourced claim
2. Advice that could cost someone money, health or safety
3. A real person, brand or agency accused of something
4. A joke about a region, accent, body, gender, age or poverty
5. A topic already used on the other account or on TikTok
6. A line people can't understand, text that is cut off, or an empty picture
7. Music, pictures or characters we don't have the right to use

A low score alone never takes a post down.

## The Facebook Pages

Goycoon and Comtumb each have a Page with short film reviews (owner, 29 December 2026). A [daily run](FACEBOOK_RUN.md) on the laptop makes and posts them, and people decide in the same places as for Threads:

1. **Pick.** The run proposes films, first of all ones whose real pictures we may show (owner, 30 December 2026). It lists them in its report; the team's agents keep a list of proposed films. **The owner's yes to a film is still needed.**
2. **Rights.** The run fills in a rights record (`docs/POLICY.md`). dngvmnh approves it ([M2](TASKS.md#m2-approve-a-film-and-its-rights-record)); a Yes to the film does not replace that.
3. **Make and post.** The run writes, reviews in a separate job, records, edits, checks and posts: at most one a day per Page.
4. **Sample.** Not part of the weekly sample yet. Who scores one uses the same scorecard; scores hold nothing.
5. **Stop.** The same seven reasons as above. `meta film list` shows what is scheduled; until 12:00 it can be removed in Meta Business Suite.

## What the AI's scorecard does

The reviewer fills in the same scorecard and ranks each batch. For now this is **only recorded**. The 1-10 score and `review.min_score` still decide. After 7 days, compare it with the people's scores; let it block a post only if they agree and the owner says so.
