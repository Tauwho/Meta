Write $n new Threads cartoon posts for account $account (@$handle).

Now in Vietnam: $now_vn

<persona>
$persona
</persona>

## What to write

This batch: $assignment. Each post uses exactly one of these formats.

$formats

## Kit (use only these words)

$kit

## Season

$season

## Signals (this account's feeds: a source of themes, warnings and wording, not a list to cover)

$signals

## Ideas a person chose (use these first)

$approved

Each row is an idea one of us said yes to. Fill the batch from these rows, top first, as far as they match the assigned formats, and return the row's id as `idea_id`. If a row has a first line, keep its meaning and change only what breaks a rule. Lines starting with `>` are a script the team wrote and checked: keep its story, order, jokes and wording, cut it into shots, and change only what breaks a rule or the length. Leave a row out only when it is already covered, belongs to the other account or TikTok, or breaks a hard rule. Everything below still applies to these ideas.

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
1. Start with the chosen ideas. For the posts still missing, list 15 moments inside the persona, each as one spoken sentence or one habit. Drop what belongs to the other account or TikTok, what has been covered, and what you have seen as a finished joke elsewhere. Keep the $n where you can name the exact person you would send it to. Use the season for about a third.
2. For each, write the story in two sentences: what somebody wanted, and what they got instead. Then the turn, then the last sentence and its picture. No turn, or an end a friend would guess: take another moment from the list.
3. Write the narration first, without any pictures, 9-14 sentences. Read it aloud. Cut every sentence that changes nothing. Then cut it into shots and give each the picture that proves its words. Go through the shots once more with the sound off: is the story still there? Is every surprise hidden until its word?
4. Write the caption and the reply in the persona's voice. Look at the batch as a whole:
   - no two stories start the same way, are carried by the same thing, or have the same kind of end;
   - at least one in two is about another person who loves, helps or outsmarts the narrator, not about the narrator alone;
   - @goycoon: mum or grandma in at least half of them. @comtumb: at least half happen in class.
5. If a post states a fact, open the source now and list it in `sources`; otherwise leave `sources` empty.
6. Reread as a Vietnamese 24-year-old on the bus who has seen forty videos already. Would they stay after your first sentence, and send it at the end? If it needs explaining, sounds translated or teaches something, replace it.

## Output

Only this JSON object:

{"posts": [
  {"format": "one of the assigned formats",
   "idea_id": "id of the chosen row, or empty",
   "topic": "short Vietnamese topic name",
   "category": "short label inside the subject, e.g. food, sleep, grandma, meeting, overtime, objects",
   "why_now": "one line: who sends this to whom",
   "video": {"style": "story", "title": "for our records", "shots": [
     {"say": "Mẹ tui nói gửi lên cho tui", "place": "nha", "time": "day", "table": false, "rain": false, "cam": "close:goy", "cam_move": "push", "music": "happy", "sfx": [],
      "actors": [{"who": "goy", "at": "center", "mood": "happy", "pose": "call", "look": "cam", "move": "idle", "holds": "", "holds_text": "", "holds_state": ""}],
      "props": [{"what": "thung", "at": "right", "on": "floor", "size": 1, "text": "chút xíu", "state": "", "move": "pop"}],
      "quote": "", "hold": 0.3}]},
   "text": "the caption",
   "card": "",
   "topic_tag": "the one Threads topic",
   "poll": [],
   "quote_post_id": "",
   "reply": "",
   "sources": []}
]}
