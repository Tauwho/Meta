# Who does what, task by task

Your section says what you own and what to do each week for Threads, Instagram and Facebook. Times are Vietnam time. "Estimate" means nobody has measured it yet.
The schedule and the roles are in [WORKFLOW.md](WORKFLOW.md).

**This repo is public.** The team's sheet and folders are named here without their links; you find the links in the private repo Tauwho/TikTok, file `docs/TASKS.md`, which is also the main copy of the shared tasks. Never put a private link, an email address, a key or a remark about a person in this repo or its issues.

**"Message dngvmnh"** means the private chat you already use together.

**Words used here.** *Board:* the Google Sheet "1 Content board". *Engine:* our program that makes and posts the videos. *Run:* the daily job on dngvmnh's laptop.

---

## Dat (`phatdat220707`)

**You own:** the scores for the Threads videos, and the check of every script for Threads, Instagram and Facebook. Your agent does the checks every day from 31 December 2026 (Tauwho/TikTok, `team/START.md`).
**You do not own:** the Threads ideas (Nhan does; that is why you score them), rendering, posting.

| Day | Task | Where it is described |
|---|---|---|
| Monday, before 16:00 | Score 7 Threads videos and the 2 shared ones (14 min, estimate) | Tauwho/TikTok, `docs/TASKS.md`, S1 |
| Monday, before 16:00 | Write the Monday note (5 min, estimate) | the same file, S2 |
| Any day, at once | Ask for a stop | the same file, S3 |

---

## Nhan (`NhanVoNguynThnh`)

**You own:** the ideas and scripts for Threads, Instagram and Facebook. Your agent writes them every day from 31 December 2026 (Tauwho/TikTok, `team/START.md`).
**You do not own:** scoring Threads (Dat does, because the ideas are yours), rendering, posting.

| Day | Task | Time |
|---|---|---|
| Monday, before 16:00 | [M1. Choose the Threads ideas](#m1-choose-the-threads-ideas) | 10 min |
| Monday, before 16:00 | Score TikTok videos and write the Monday note: Tauwho/TikTok, `docs/TASKS.md`, S1 and S2 | 19 min |
| Any day, at once | Ask for a stop: the same file, S3 | 2 min |

### M1. Choose the Threads ideas

> **From 31 December 2026 the daily agents do this** (Tauwho/TikTok, `team/DAILY.md`). What follows is the way by hand, and still says what a good idea is.

- **Task:** Say Yes or No to the Threads ideas on the board, and write a better first line where you have one.
- **Why:** The run writes your Yes ideas before its own.
- **When:** Monday, before 16:00. 10 minutes (estimate).
- **You need:** The board, **Ideas** tab.
- **Steps:**
  1. Menu **Data**, **Create filter view**: your own filter, which does not change what others see. Set **Engine** to `Threads`, **Who decides** to `Nhan`, **Decision** to empty.
  2. Read **Idea**. Think of it as a story of 28 to 60 seconds with a narrator: one ordinary thing gets out of hand, then a warm or surprising end.
  3. In **Decision**, choose `Yes` or `No`. Not sure: leave it empty.
  4. For a Yes, write the first sentence in **Better title or first line**, in Vietnamese, if you can beat the idea's own words.
  5. A new idea of your own: add a row at the bottom. **ID** `TH-A` or `TH-B` and a number nobody uses, **Engine** `Threads`, **Account** `@goycoon` or `@comtumb`, **Format** `chuyennha` for @goycoon or `chuyenlam` for @comtumb, then **Idea**, **Who decides** `Nhan`, **Decision** `Yes`.
  6. The older rows say `noithiet`, `votri`, `pov` or `hopkin`. Leave that: the engine tells them in the new format.
- **Acceptance criteria:**
  - [ ] At least 14 ideas say `Yes` and have an empty **Used in video**, 7 per account (one week at 2 posts a day needs 14 per account; the run fills the rest).
  - [ ] Every Yes for @goycoon is about home, food, family, sleep, weather or the cat; every Yes for @comtumb about work, class or gadgets.
  - [ ] No Yes is about love (TikTok's subject), scams, news or politics.
  - [ ] No joke is about a region, accent, body, gender, age or poverty, or about a real person or brand.
  - [ ] Every Yes that only fits Tết has `Tết` in **Season**; every other row has that column empty. The engine knows no other season yet: message dngvmnh if you need one.
- **Definition of done:** The choices are in the board; it saves by itself. dngvmnh copies them to the engine on Monday before 17:30, and the run at 22:00 uses them.
- **Example:** `Củ tỏi để lại tờ giấy: "tui đi luôn nha"`. You do not guess the end. Weak: a joke everybody has seen, with nobody in it.
- **If you miss it:** The run takes earlier Yes ideas, then its own from `prompts/ideas/`. Posts go out as usual.
- **If something is wrong:** You said Yes to something unsafe: change it to `No` and message dngvmnh the same day.
- **Prompt for your AI:**

```text
You help me choose story ideas for two Vietnamese Threads accounts. I decide; you only advise.

Context
- @goycoon, a raccoon: home, food, family, sleep, laziness, weather, a cat. Format: chuyennha.
- @comtumb: work, class, talking gadgets. Format: chuyenlam.
- Each story is 28 to 60 seconds, told by one narrator over 3D cartoon rooms. One ordinary thing gets out of hand; near the end comes one warm or surprising turn.
- The accounts never share a topic. No love or couples, scams, news or politics. No joke about a region, accent, body, gender, age or poverty. No real people or brands.

Files to read, if you can open the public repo github.com/Tauwho/Meta: docs/SCORECARD.md, docs/POLICY.md, prompts/ideas/A.md, prompts/ideas/B.md. If you cannot, say so and go on.

Input: I will paste rows from our board: ID, Account, Format, Season, Idea.

Steps
1. For each row say Yes, No or Unsure, with one reason of at most 12 words.
2. For each Yes, write two first lines in natural Southern Vietnamese, at most 12 words each, and the turn at the end in one sentence.
3. Point out ideas that are too alike, and ideas whose end anybody would guess.

Do not: decide for me, copy a joke you know from somewhere, or change the ID or the format.

Acceptance: every row I pasted is in your answer once; every Yes has two first lines and an end.

Output: one table with the columns ID | Verdict | Reason | First line 1 | First line 2 | The end. Then your three strongest picks per account.

If I have not pasted any rows yet, ask me for them and stop.
```

---

## dngvmnh

**You own:** the engine, the laptop, the accounts and tokens, the yes to a film and its rights record, posting, stops, and answering replies.
**You do not own:** which Threads ideas are used (Nhan) and the scores (Dat).

| Day | Task | Time |
|---|---|---|
| When the Facebook run lists a film, before 13:00 the next day | [M2. Approve a film and its rights record](#m2-approve-a-film-and-its-rights-record) | 10 min a film |
| When asked, at once | [M3. Stop a post on Threads, Instagram or Facebook](#m3-stop-a-post-on-threads-instagram-or-facebook) | 5 min |
| When a run reports it | [M4. Fix a token](#m4-fix-a-token) | 15 min |
| After the Threads run, by the next evening | [M5. Answer replies](#m5-answer-replies) | 10 min |

Shared with TikTok and YouTube, in Tauwho/TikTok, `docs/TASKS.md`: copy the chosen ideas (T3, only until the first checked team script), prepare the weekly sample (T4, Sunday before 20:00), check the runs (T5, every day).

### M2. Approve a film and its rights record

- **Task:** Say yes or no to posting a review of a film, after reading why we may use it.
- **Why:** The channel is yours, and so is the risk; the run may not decide this.
- **When:** When the Facebook run's report lists films "waiting for your yes", before the next run at 13:00. 10 minutes a film (estimate).
- **You need:** `rights/<film>.json` in the folder `ReviewPhim` on the laptop; the film rules in [POLICY.md](POLICY.md).
- **Steps:**
  1. Open the record. `"drawn": true` means we hold no rights: our own drawings only. Without it, real footage is used.
  2. Real footage: open the page in `source` and the one in `licence_url`. Check that the licence allows cutting and commercial use (CC BY or CC0, never NC or ND), or that `us` and `vietnam` both start with `Free` and say why.
  3. Drawn: read `limits` and `good_until`.
  4. Yes: set `"approved_for": "posting"` and add `"approval": "Owner, <date>: <your words>"`. No: leave `"nothing yet"` and add the reason to `limits`.
  5. Or tell Claude in the chat which films you approve, by name; it fills in the record with your words.
- **Acceptance criteria:**
  - [ ] You opened the licence page yourself today (real footage).
  - [ ] Title, year and director in the record match that page.
  - [ ] `credit_line` names the film, the maker and the licence with its address.
  - [ ] `approval` has your words and the date.
  - [ ] For a drawn film, `good_until` is on or after the day it would be public.
- **Definition of done:** The record says `posting`. `ReviewPhim` has no copy on GitHub, so nothing is pushed. The next run makes the video and sends it.
- **Example:** `singularity`: CC BY 4.0, read on the film's own last card, so its real pictures may be shown. `avengers`: no rights held, so every picture is ours.
- **If you miss it:** The run uses films you approved earlier. With none left, that Page gets no post that day.
- **If something is wrong:** You approved a film by mistake: set `"nothing yet"`. Already sent: [M3](#m3-stop-a-post-on-threads-instagram-or-facebook).
- **Prompt for your AI:** (Claude Code on the laptop)

```text
Show me the films waiting for my approval, so that I can say yes or no. The decision is mine alone.

Context: ~/social-automation/ReviewPhim/rights/ holds one JSON record per film. "approved_for": "posting" lets our daily run publish a review on Facebook. Films we may show (free licence or public domain) come before drawn reviews of films we hold no rights to.

Files to read: every rights/*.json there; docs/POLICY.md in ~/social-automation/Meta, the rule about film reviews.

Steps
1. List every record whose approved_for is "nothing yet". ("private pilot only" means it is not waiting.)
2. For each, open the source and licence pages again. Say whether title, year, director and licence match the record.
3. Say what is weak: a licence seen only in a search result, a missing credit line, a good_until too close.
4. Give a recommendation in one sentence, then ask me: which of these do you approve?
5. Only after I name the films: set approved_for to "posting" for exactly those and put my words and today's date in "approval".

Do not: approve anything I did not name, download a film, change a fact to make it fit, or send a post.

Acceptance: every waiting film is listed; each licence was opened today, or you say it could not be opened; no record changes before my answer.

Output: a table with Film | Page | Real footage or drawn | Licence, checked where | Weak points | Your advice.
```

### M3. Stop a post on Threads, Instagram or Facebook

- **Task:** Keep a waiting post from going out, or take a public one down.
- **Why:** Only you can reach the accounts, and the publisher sees only what is pushed.
- **When:** At once when Dat, Nhan or you see one of the [seven reasons](WORKFLOW.md#stop-a-post). 5 minutes (estimate).
- **You need:** The laptop, folder `~/social-automation/Meta`; the Instagram app; Meta Business Suite for Facebook.
- **Steps:**
  1. `git pull --rebase --autostash`
  2. **Waiting on Threads:** `.venv/bin/meta queue` shows the IDs. `.venv/bin/meta reject <id>`, then `git add data/posts.jsonl data/events.jsonl`, `git commit -m "Stopped <id>"`, `git push`. This stops Instagram too.
     Then `.venv/bin/meta queue` again: the post is gone from the list.
  3. **Public on Threads:** `.venv/bin/meta delete <id>` removes it for good. Commit and push as above, or its Instagram copy may still go out.
  4. **Public on Instagram:** delete the Reel in the Instagram app, on the right account.
  5. **Facebook:** `.venv/bin/meta film list` shows what is waiting. In Meta Business Suite, choose the Page, then Planner or Content, and delete the scheduled or public Reel. Take back the film's approval in its rights record ([M2](#m2-approve-a-film-and-its-rights-record)).
  6. Tell the person who asked.
- **Acceptance criteria:**
  - [ ] After the last change, `meta queue` does not list the post; a public one cannot be opened when you are logged out.
  - [ ] A public Threads video is also gone from Instagram.
  - [ ] The commit is on `origin/main` (Threads and Instagram).
  - [ ] The person who asked has an answer.
- **Definition of done:** The post cannot go out or is gone on every platform it was on. Threads and Instagram: the next run fills the place. Facebook: that day stays empty on that Page.
- **Example:** `meta reject 20261229T091408-A1`
- **If you miss it:** Threads and Instagram post in the next window, Facebook at 12:00.
- **If something is wrong:** Everything on Threads and Instagram must stop: `gh workflow disable publish.yml -R Tauwho/Meta`, then cancel the run in progress with `gh run cancel <id> -R Tauwho/Meta`. All of Facebook: `facebook.enabled: false` in `config/meta.yaml`, push, and delete what is scheduled in Business Suite.
- **Prompt for your AI:** (Claude Code on the laptop)

```text
Stop one post of ours: <ID, title or link> on <Threads, Instagram or Facebook>, because <reason>.

Context: ~/social-automation/Meta. A GitHub Actions job publishes to Threads and then Instagram from data/posts.jsonl on origin/main, so a stop counts only after a push. Facebook holds its own scheduled posts. The repo is public.

Files to read: docs/WORKFLOW.md ("Stop a post"), docs/TASKS.md (task M3) and CLAUDE.md in that folder.

Steps
1. On branch main, git pull --rebase --autostash. Find the post; show me its ID, account, first line, state and platform.
2. More than one matches, or none does: ask me and stop.
3. Waiting on Threads: .venv/bin/meta reject <id>. Run .venv/bin/meta queue: the post must be gone. Commit data/posts.jsonl and data/events.jsonl, push.
4. Public on Threads: ask me to confirm, because deleting is final. After my yes: .venv/bin/meta delete <id>, commit data/posts.jsonl and data/events.jsonl, push (else Instagram may still get it).
5. Instagram or Facebook: tell me exactly where I have to delete it by hand.

Do not: touch another post, post a replacement, open the platforms in a browser, print a token, write the reason into the public repo if it names a person, or add AI co-author lines.

Acceptance: exactly one post changed; meta queue no longer lists it; the commit is on origin/main; you listed every platform it is still on.

Output: ID | Platform | State before | State after | What is left for me.
```

### M4. Fix a token

- **Task:** Give the engine access to an account again.
- **Why:** A refused token stops every post on that account.
- **When:** When a run's report says "user must run `meta auth`" or `ig-auth`, or `meta fb-check` fails. 15 minutes (estimate).
- **You need:** Your logins; the laptop, folder `~/social-automation/Meta`. Type or paste tokens only into the command's hidden prompt, never into a chat.
- **Steps:**
  1. **Threads:** `.venv/bin/meta refresh A` (or `B`). Still refused: `.venv/bin/meta auth A` and follow the link.
  2. **Instagram:** make a new token as in [INSTAGRAM.md](INSTAGRAM.md), step 3, then `.venv/bin/meta ig-auth A` (or `B`).
  3. **Facebook:** make a new token as in [FACEBOOK.md](FACEBOOK.md#making-a-new-token-after-a-leak-or-if-one-stops-working), then `.venv/bin/meta fb-auth A` (or `B`) and `.venv/bin/meta fb-check`.
  4. After Threads or Instagram: `.venv/bin/meta push-secrets`, because the publisher uses its own copy. Then `gh workflow run publish.yml -R Tauwho/Meta`.
- **Acceptance criteria:**
  - [ ] `meta whoami A` and `B` name the right accounts (Threads).
  - [ ] `meta fb-check` says OK for both Pages (Facebook).
  - [ ] The next publisher run is green, and its log has no token error.
  - [ ] `git status` does not list `.env`.
- **Definition of done:** The check above passes. Nothing is committed: tokens live only in `.env` and in GitHub's secrets.
- **Example:** The report says `B: Session has expired`: step 1 for `B`, then step 4.
- **If you miss it:** That account posts nothing. Waiting posts expire after 5 days.
- **If something is wrong:** A token may have leaked: revoke it in Meta's settings first, then make a new one.
- **Prompt for your AI:** (Claude Code on the laptop)

```text
Find out which account token of our Meta engine is refused, and guide me through replacing it. I handle every token and login myself.

Context: ~/social-automation/Meta. Threads and Instagram are published by GitHub Actions with secrets copied by `meta push-secrets`; Facebook is posted from this laptop only.

Files to read: docs/TASKS.md (task M4), docs/AGENT_RUN.md ("Self-healing"), docs/INSTAGRAM.md and docs/FACEBOOK.md in that folder.

Steps
1. Check without changing anything: .venv/bin/meta whoami A, whoami B, fb-check, and the log of the last failed publish run.
2. Name the platform, the account and the exact error.
3. Give me the steps one at a time and wait after each. I run every auth command in my own terminal.
4. When I say it is done, check again.

Do not: ask for, print, log or commit a token; open .env in your answer; publish or delete a post.

Acceptance: every account answers; the publisher's newest run is green; git status shows no secret file.

Output: Platform | Account | Error | What I must do | Result after the fix.
```

### M5. Answer replies

- **Task:** Answer the replies real people left on Threads.
- **Why:** Threads shows a post to more people when there is a conversation, and an automatic answer is against our rules.
- **When:** The evening after the run that lists them, before 22:00. 10 minutes (estimate).
- **You need:** The list at the end of the Threads run's report, or `.venv/bin/meta replies`; the Threads app.
- **Steps:**
  1. Read the list. Skip insults, adverts and bait.
  2. Answer in the Threads app from the account that posted, in that character's voice.
  3. Somebody points out a mistake: check it. If they are right, thank them and do [M3](#m3-stop-a-post-on-threads-instagram-or-facebook).
- **Acceptance criteria:**
  - [ ] `meta replies` lists only ones you chose to skip.
  - [ ] No answer was sent by a program.
  - [ ] @goycoon and @comtumb did not answer each other.
  - [ ] No answer gives health, legal or money advice, or argues about politics.
- **Definition of done:** The answers are public. Nothing is committed.
- **Example:** "Y chang nhà tui 😭" gets "Má mấy bà cũng giấu hộp bánh hả?" (Shows the tone; not a real exchange.)
- **If you miss it:** Nothing stops; the list is there again after the next run.
- **If something is wrong:** Harassment or a threat: hide or report it in the app, do not answer.
- **Prompt for your AI:**

```text
Suggest answers to replies under our Threads posts. I choose and post them by hand.

Context: @goycoon is a warm, cheeky raccoon (home, food, family). @comtumb is a polite, slightly nerdy boy in his first job (work, class, gadgets). Vietnamese, Southern and casual: nha, á, hông, nè. The two accounts never talk to each other.

Files to read: none are needed.

Input: I will paste each reply with the account and the post it belongs to.

Steps
1. Sort each reply: answer, skip or check (it says we made a mistake).
2. For "answer", write two options of at most 15 words, one of them a question back.
3. For "check", say which claim has to be checked. Do not defend it.

Do not: post anything, promise anything, give health, legal or money advice, joke about a region, body, gender, age or poverty, or write more than I asked.

Acceptance: every reply I pasted is sorted once; every "answer" has two options.

Output: a table with Reply | Sort | Option 1 | Option 2 | Note.

If I have not pasted any replies yet, ask me for them and stop.
```

---

## baofrovn

Role not decided yet.

---

## The AI runs

They follow their files; a change to a run is a change to its file.

| What | File |
|---|---|
| Daily Threads and Instagram run: ideas, stories, filming | [SCHEDULED_RUN.md](SCHEDULED_RUN.md), with the steps in [AGENT_RUN.md](AGENT_RUN.md) |
| Daily Facebook run: film reviews, posting | [FACEBOOK_RUN.md](FACEBOOK_RUN.md) |
| Publishing to Threads and Instagram, no AI | [publish.yml](../.github/workflows/publish.yml) |
| Writing, and the check by a separate job | [prompts/write.md](../prompts/write.md), [prompts/review.md](../prompts/review.md) |

They never approve a film, never fill in a person's score, and never wait for an answer from Dat or Nhan.
