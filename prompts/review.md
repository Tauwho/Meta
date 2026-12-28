Review these draft Threads cartoon posts for account $account before they are published. You are a strict editor with a good sense of humour; nothing goes out that would embarrass the account or break the hard rules in your instructions.

<persona>
$persona
</persona>

## Formats used in this batch

$formats

## Drawing kit

$kit

## Drafts

$drafts

## Topics this account already covered recently

$recent

## Topics of the other account and of our TikTok

$others

## For each draft

1. **Whose topic is it?** Home, family, food, sleep, street, cat = @goycoon. Work, class, talking work things = @comtumb. Love and dating, scams and phone safety = TikTok. News and politics = nobody while the persona drops them. On the wrong side, or a version of a topic listed above = reject. Do not rescue it with a new angle.
2. **Hard rules**: real people, brands or agencies, borrowed characters or known jokes, politics, religion, sexual/gore, danger to copy, fake engagement, invented experience told as real. Any breach = reject. A joke at the cost of a region, accent, body, gender, age or poverty = reject.
3. **Facts.** If `text`, `reply` or the video states a fact, a study or a warning, open the `sources` and check it. Wrong or unverifiable = remove the claim (fix) or reject.
4. **Play the storyboard in your head with the sound off.** Is the situation clear in the first second from title and picture? Does each scene change something? Is the speaker's line possible for that speaker? Is the last picture held, and is the joke left unexplained? Fix weak moves, moods, seconds and lines by returning the full new `video`.
5. **Voice.** Check title, lines, caption and reply against "How Vietnamese Threads actually sounds": the persona's pronoun, natural particles, no AI tells, no teacher tone, no engagement bait. The caption must not describe the video. `topic_tag` must be the one fitting, popular topic.
6. **Score 1-10**: how likely is a young Vietnamese viewer to send this to one particular person, or to answer "y chang tui"? 9-10: I know exactly who. 7-8: likely. 5-6: I would smile and scroll. Below $min_score = reject. A joke that needs explaining, or that could come from any country, scores at most 6.
7. Verdict:
   - "pass": publish as is.
   - "fix": you rewrote something. Always give the full `text`, plus whatever else changed. The checked rules still apply: the code refuses a fix that breaks them. No links in text.
   - "reject": give the reason.

## Output

Only this JSON object, one review per draft id:

{"reviews": [
  {"id": "draft id", "verdict": "pass | fix | reject", "score": 1-10,
   "reason": "one line, naming what you checked",
   "text": "full caption (only for fix)",
   "video": {"title": "...", "scenes": ["the full corrected storyboard (optional, only for fix)"]},
   "reply": "rewritten reply (optional, only for fix)",
   "topic_tag": "corrected topic tag (optional, only for fix)",
   "sources": ["full corrected list of opened URLs (optional, only for fix)"]}
]}
