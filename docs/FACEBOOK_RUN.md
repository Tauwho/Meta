status: off

# Facebook daily run (scheduled task on the always-on laptop)

Every day around 12:30, after the other engines, the laptop's scheduled task pulls `main` and follows this file. It **makes** one short film review for each Page, Goycoon (A) and Comtumb (B), and **posts** it. While line 1 says `status: off` it stops there. To start: the owner has watched the pilot films and approved them, `facebook.enabled` in `config/meta.yaml` is `true`, and line 1 here says `status: on`.

The films project is `../ReviewPhim`; how to use its tools: `../ReviewPhim/docs/MAKE.md`. The rules for film reviews are in [POLICY.md](POLICY.md). Read both first.

1. **One heavy job at a time.** If `pgrep -af "meta cards|tt render|blender|remotion|yt make|src/make.py"` shows another engine at work, wait 15 minutes and look again, up to 8 times. Still busy: stop and say so.
2. `bash scripts/setup-linux.sh`, then `.venv/bin/meta film list`. Send first whatever was finished but not sent: `meta film check <key>`, then step 8.
3. **Pick a film per Page** whose rights record in `../ReviewPhim/rights/` says `"approved_for": "posting"` and which has no review yet, or whose next part is due. A Page never gets a film the other Page had. None left for a Page: skip it, and do step 9.
4. **Get and understand it:** the film file (only the copy named in its rights record), its dialogue with times, its shots. Look at the shot sheets yourself. A drawn review (`"drawn": true` in the record) has no film file and never gets one: work only from the facts in its record, open each source again, and correct or drop what changed.
5. **Write** `scripts/<key>.json` in Vietnamese: `account`, `title`, `credit`, `caption` (names the film's title, year and director, no link), and `lines`, each with the shot it plays over and a `kind`. 75 to 85 seconds. The strangest moment first, then who wants what, three steps that each make it worse, the twist, a last verdict. At least half the lines are our own joke, opinion or comparison (`kind` other than `plot`). Jokes are about what the characters decide, never about victims, looks, race or gender.
6. **Review** in a separate job that did not write it: every plot claim against the dialogue and pictures (drawn review: every fact against its source, and every drawing for anything copied from the film), the half-comment rule, the hard rules in `prompts/system.md`, and whether a Vietnamese viewer would laugh. Save `reviews/<key>.json`: `{"verdict": "pass" or "reject", "script": "<sha256 of the script file>", "reason": "..."}`. Any change to the script needs a new review. Two rejections: drop it and say why.
7. **Record, edit, look.** Record the voice, render the video, then look at its sheet of stills: an empty picture, covered face, cut-off text or a shot that does not fit its line is fixed before going on.
8. **Send it:** `.venv/bin/meta film check <key>`, and when it is clean `.venv/bin/meta film post <key>`. Facebook publishes it by itself at the next free 12:00. A refusal is final until its cause is fixed: never edit a rights record, a review or a check to get past it. After "network error", run the same command once more: it asks Facebook first and never sends twice. Then commit `data/facebook.jsonl` ("facebook: <keys>"), `git pull --rebase --autostash`, `git push`.
9. **Next films.** When fewer than six approved films are waiting, fill in rights records for up to three more, with `"approved_for": "nothing yet"`, and list them for the owner. Only the owner turns one into `"posting"`. No complete record, no download.
10. **Report:** what was sent, with its time and Page; how long the run took; anything refused; films waiting for the owner's yes first of all.

No browser automation of Facebook, no comments, likes or follows, and never print or log a token. No AI co-author trailers on commits.
