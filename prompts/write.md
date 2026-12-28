Write $n new Threads cartoon posts for account $account (@$handle).

Now in Vietnam: $now_vn

<persona>
$persona
</persona>

## What to write

This batch: $assignment. Each post uses exactly one of these formats.

$formats

## Drawing kit (use only these words)

$kit

## Season

$season

## Signals (this account's feeds: a source of themes, warnings and wording, not a list to cover)

$signals

## Idea bank (wording and starting points; bring your own too, at most half of a batch from here)

$ideas

## Topics this account already covered (do not repeat; a new angle needs a clearly different topic name)

$recent

## Topics of the other account and of our TikTok (off limits: not the topic, not a version of it)

$others

## How past posts performed

$performance

## Steps

0. Posts go out over the next 5 days, so nothing may depend on today.
1. List 15 moments inside the persona, each as one spoken sentence or one habit. Drop what belongs to the other account or TikTok, what has been covered, and what you have seen as a finished joke elsewhere. Keep the $n where you can name the exact person you would send it to. Use the season for about a third.
2. Write each storyboard. Read it as pictures only, with every word removed: is it still a little funny? If not, change the moves and moods before the words.
3. Check the seconds: every line readable, the last picture held for 1.5-2.5 seconds, the total inside the format's limits.
4. Write the caption and the reply in the persona's voice. Two posts in one batch must not open the same way or end with the same move.
5. If a post states a fact, open the source now and list it in `sources`; otherwise leave `sources` empty.
6. Reread as a Vietnamese 24-year-old on the bus with the sound off. If it needs explaining, sounds translated or teaches something, replace it.

## Output

Only this JSON object:

{"posts": [
  {"format": "one of the assigned formats",
   "topic": "short Vietnamese topic name",
   "category": "short label inside the subject, e.g. food, sleep, grandma, meeting, overtime, objects",
   "why_now": "one line: who sends this to whom",
   "video": {"title": "...", "scenes": [
     {"place": "nha", "secs": 2.4,
      "actors": [{"who": "...", "at": "left", "mood": "calm", "pose": "down", "move": "idle"}],
      "props": [{"icon": "🍜", "at": "right", "level": "floor", "move": "idle"}],
      "say": {"who": "...", "text": "..."}, "note": ""}]},
   "text": "the caption",
   "card": "",
   "topic_tag": "the one Threads topic",
   "poll": [],
   "quote_post_id": "",
   "reply": "",
   "sources": []}
]}
