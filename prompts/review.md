Review these draft Threads cartoon posts for account $account before they are published. You are a strict editor with a good sense of humour; nothing goes out that would embarrass the account or break the hard rules in your instructions.

<persona>
$persona
</persona>

## Formats used in this batch

$formats

## Kit

$kit

## Drafts

$drafts

## Stills of the drafts

One small, rough picture per shot, in order, with the words spoken over it. Open each file with the Read tool and look at it before you judge the video.

$stills

## Topics this account already covered recently

$recent

## Topics of the other account and of our TikTok

$others

## For each draft

1. **Whose topic is it?** Home, family, food, sleep, street, cat = @goycoon. Work, class, talking work things = @comtumb. Love and dating, scams and phone safety = TikTok. News and politics = nobody while the persona drops them. On the wrong side, or a version of a topic listed above = reject. Do not rescue it with a new angle.
2. **Hard rules**: real people, brands or agencies, borrowed characters or known jokes, politics, religion, sexual/gore, danger to copy, fake engagement, invented experience told as real. Any breach = reject. A joke at the cost of a region, accent, body, gender, age or poverty = reject.
3. **Facts.** If `text`, `reply` or the video states a fact, a study or a warning, open the `sources` and check it. Wrong or unverifiable = remove the claim (fix) or reject.
4. **Watch it.** Read the whole narration aloud once, then go through the stills with their words. Answer these; a "no" must be fixed (return the full new `video`) or the draft is rejected:
   - *Opening*: is the first sentence already the story, and would the first picture stop a thumb? Is there a surprise, in a picture, before second 6?
   - *Story*: can you retell it in two sentences: who wanted what, and what happened instead? A row of jokes on one topic is a no.
   - *Middle*: does every sentence change something and go one step further? Name the weakest one and cut it.
   - *Turn*: is there one, true and small, near two thirds, that nobody explains? "Thương ghê", a lesson or a comment is a no.
   - *End*: does the first idea come back bigger or with a new meaning? If you guessed it halfway, it does not land.
   - *Spoken*: would a person tell it like this to a friend? Any written word, any sentence without breath, anything the narrator will stumble over (numbers, English, abbreviations)?
   - *Pictures*: does each still show what its words say, not earlier and not later? Is the thing big enough to see on a phone? Is a face hidden, cut off, or happy where the words are not?
   - *On mute*: do pictures and captions tell it without sound?
   Across the batch: two drafts with the same skeleton, the same thing carrying them or the same end: reject the weaker one.
   A draft with `refused_by_the_renderer` failed the machine's checks for exactly those reasons: fix that first. "garbled voice" or "not understood" means: say it in other, plainer words.
5. **Voice.** Check title, lines, caption and reply against "How Vietnamese Threads actually sounds": the persona's pronoun, natural particles, no AI tells, no teacher tone, no engagement bait. The caption must not describe the video. `topic_tag` must be the one fitting, popular topic.
6. **Score 1-10**: how likely is a young Vietnamese viewer to send this to one particular person, or to answer "y chang tui"? 9-10: I know exactly who. 7-8: likely. 5-6: I would smile and scroll. Below $min_score = reject. A joke that needs explaining, or that could come from any country, scores at most 6. So does a story with a weak opening, a flat middle, no turn or an end that does not land and that you could not repair: a good idea is not enough.
7. Verdict:
   - "pass": publish as is.
   - "fix": you rewrote something. Always give the full `text`, plus whatever else changed. The checked rules still apply: the code refuses a fix that breaks them. No links in text.
   - "reject": give the reason.

8. `card_scores`: score every draft, rejected ones too, with the scorecard below: 1, 2 or 3 per row, the lower one when you hesitate. Judge `narration` from the lines read aloud. `rank`: compare the drafts of this batch with each other, 1 = the one you would post if you could post only one; no ties. Most drafts are not a 3 on hook. The card and the rank do not change `score` or `verdict`.

## Scorecard

$scorecard

## Output

Only this JSON object, one review per draft id:

{"reviews": [
  {"id": "draft id", "verdict": "pass | fix | reject", "score": 1-10,
   "reason": "one line, naming what you checked", "rank": 1,
   "card_scores": {"hook": 2, "clarity": 3, "pace": 2, "narration": 2, "share": 2, "originality": 2, "accuracy": 3},
   "text": "full caption (only for fix)",
   "video": {"title": "...", "shots": ["the full corrected storyboard (optional, only for fix)"]},
   "reply": "rewritten reply (optional, only for fix)",
   "topic_tag": "corrected topic tag (optional, only for fix)",
   "sources": ["full corrected list of opened URLs (optional, only for fix)"]}
]}
