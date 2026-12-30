# How the content is decided

People choose the ideas and score a small weekly sample. The AI drafts and checks every post. Nobody scores their own work. **No post waits for an answer from the team** (owner, 30 December 2026): not on Threads, Instagram or Facebook.

## The week

1. **Ideas.** The content owner says Yes or No to the ideas on the team's board, and may write a better first line.
2. **Copy them here.** Export the board's ideas as CSV, then `meta ideas <file.csv>`, commit `data/ideas.jsonl`, push. Only the ID, account, format, season, idea and first line are copied, because this repo is public.
3. **Every night** the run writes the approved ideas first, then uses `prompts/ideas/` and its own. If nobody chose anything, it works as before.
4. **Sample.** Someone else scores about 7 cartoons with `docs/SCORECARD.md`, without looking at the numbers first: the best, the worst and the rest at random, every format included. `meta scores` lists the AI's own scorecards for the last 7 days.
5. **Learn.** One thing to repeat, one to stop, one to test. The next ideas follow it.

## Stop a post

`meta reject <id>`, then commit and push: the publisher only sees what is pushed. If it is already public, `meta delete <id>` removes it for good, and the Instagram copy has to be deleted in the app. Do it for any of these:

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

1. **Pick.** The content owner of the matching Threads account says Yes or No to films, as with ideas. No answer: the run goes on with the films dngvmnh approved.
2. **Rights.** The run fills in a rights record (`docs/POLICY.md`). dngvmnh approves it; a Yes to the film does not replace that.
3. **Make and post.** The run writes, reviews in a separate job, records, edits, checks and posts: at most one a day per Page.
4. **Sample.** Film reviews are part of the weekly sample and use the same scorecard. Scores hold nothing.
5. **Stop.** The same seven reasons as above. `meta film list` shows what is scheduled; until 12:00 it can be removed in Meta Business Suite.

## What the AI's scorecard does

The reviewer fills in the same scorecard and ranks each batch. For now this is **only recorded**. The 1-10 score and `review.min_score` still decide. After 7 days, compare it with the people's scores; let it block a post only if they agree and the owner says so.
