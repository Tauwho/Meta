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

Two pictures per shot, in order, with their times. Open each file with the Read tool and look at it before you judge the video.

$stills

## Topics this account already covered recently

$recent

## Topics of the other account and of our TikTok

$others

## For each draft

1. **Whose topic is it?** Home, family, food, sleep, street, cat = @goycoon. Work, class, talking work things = @comtumb. Love and dating, scams and phone safety = TikTok. News and politics = nobody while the persona drops them. On the wrong side, or a version of a topic listed above = reject. Do not rescue it with a new angle.
2. **Hard rules**: real people, brands or agencies, borrowed characters or known jokes, politics, religion, sexual/gore, danger to copy, fake engagement, invented experience told as real. Any breach = reject. A joke at the cost of a region, accent, body, gender, age or poverty = reject.
3. **Facts.** If `text`, `reply` or the video states a fact, a study or a warning, open the `sources` and check it. Wrong or unverifiable = remove the claim (fix) or reject.
4. **Watch it.** Go through the stills, then read every line aloud at its place. Answer these; a "no" must be fixed (return the full new `video`) or the draft is rejected:
   - *Opening*: would the first picture alone stop a thumb? A strong face, or something wrong, and somebody acting at once. A calm person in a room is a no.
   - *Scene*: does somebody want something from somebody else, and does every line push or push back? Lines that report a situation or a feeling to nobody are a no (except the one inner voice of `votri`).
   - *Question*: by second 3, do I know who wants what, and do I want to see who wins?
   - *Middle*: does every shot change what I know or feel? Two shots with the same information: cut one. Does the push come back stronger before it breaks? Is there one silent face after the turn? A time card ("sáng hôm sau") that only skips the work of a turn is a no.
   - *Punchline*: does the last shot go one step further than I expected, in a picture, with air after it? Cover the last two shots: if you guessed them, it does not land. An ending that only comments, explains, poses or repeats the first line is a no.
   - *On mute*: do pictures and bubbles tell the whole joke without sound?
   - *Aloud*: would that character really say it, that short? Does its `act` say what the character wants there, in plain English? Is there a pause that nobody needs? Does the music change or stop where the joke turns?
   - *Pictures*: is the thing the joke is about big enough to see on a phone? Is anybody hidden, cut off, or looking the wrong way?
   Across the batch: two drafts with the same skeleton or the same last move: reject the weaker one.
   A draft with `refused_by_the_renderer` failed the machine's checks for exactly those reasons: fix that first. "garbled voice" or "not understood" means: say it in other, plainer words.
5. **Voice.** Check title, lines, caption and reply against "How Vietnamese Threads actually sounds": the persona's pronoun, natural particles, no AI tells, no teacher tone, no engagement bait. The caption must not describe the video. `topic_tag` must be the one fitting, popular topic.
6. **Score 1-10**: how likely is a young Vietnamese viewer to send this to one particular person, or to answer "y chang tui"? 9-10: I know exactly who. 7-8: likely. 5-6: I would smile and scroll. Below $min_score = reject. A joke that needs explaining, or that could come from any country, scores at most 6. So does a video with a weak opening, a flat middle or a punchline that does not land and that you could not repair: a good idea is not enough.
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
