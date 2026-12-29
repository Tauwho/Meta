# How the content is decided

People choose the ideas and score a small weekly sample. The AI drafts and checks every post. Nobody scores their own work.

## The week

1. **Ideas.** The content owner says Yes or No to the ideas on the team's board, and may write a better first line.
2. **Copy them here.** Export the board's ideas as CSV, then `meta ideas <file.csv>`, commit `data/ideas.jsonl`, push. Only the ID, account, format, season, idea and first line are copied, because this repo is public.
3. **Every night** the run writes the approved ideas first, then uses `prompts/ideas/` and its own. If nobody chose anything, it works as before.
4. **Sample.** Someone else scores about 7 cartoons with `docs/SCORECARD.md`, without looking at the numbers first: the best, the worst and the rest at random, every format included. `meta scores` lists the AI's own scorecards for the last 7 days.
5. **Learn.** One thing to repeat, one to stop, one to test. The next ideas follow it.

## Stop a post

`meta reject <id>`, then commit and push: the publisher only sees what is pushed. If it is already public, `meta delete <id>` removes it for good, and the Instagram and Facebook copies have to be deleted by hand on the account and on the Page (the command names them). Do it for any of these:

1. A wrong, invented or unsourced claim
2. Advice that could cost someone money, health or safety
3. A real person, brand or agency accused of something
4. A joke about a region, accent, body, gender, age or poverty
5. A topic already used on the other account or on TikTok
6. A line people can't understand, text that is cut off, or an empty picture
7. Music, pictures or characters we don't have the right to use

A low score alone never takes a post down.

## The Facebook Pages

Goycoon and Comtumb each have a Page. The owner chose short film reviews for them on 29 December 2026. They follow this same workflow, with no second way in:

1. **Pick.** The content owner of the matching Threads account says Yes or No to films, as with ideas.
2. **Rights.** No film is used before its rights record is complete (`docs/POLICY.md`). A Yes does not replace it.
3. **Script and review.** The AI drafts; a separate job checks the plot facts and that at least half the lines are our own comment.
4. **Score.** Someone other than the person who picked the film scores the finished video with `docs/SCORECARD.md`. During the pilot this is every video, not a sample, and one without a score waits.
5. **Post.** dngvmnh posts through the official API, at most one a day per Page.

`facebook.videos` in `config/meta.yaml` stays empty until the content owners have agreed to this workflow, the pilot is approved and the film reviews are connected to the publisher.

## What the AI's scorecard does

The reviewer fills in the same scorecard and ranks each batch. For now this is **only recorded**. The 1-10 score and `review.min_score` still decide. After 7 days, compare it with the people's scores; let it block a post only if they agree and the owner says so.
