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

Each row is an idea one of us said yes to. Fill the batch from these rows, top first, as far as they match the assigned formats, and return the row's id as `idea_id`. If a row has a first line, keep its meaning and change only what breaks a rule. Leave a row out only when it is already covered, belongs to the other account or TikTok, or breaks a hard rule. Everything below still applies to these ideas.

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
2. For each, write one sentence: who wants what from whom, and what happens instead. No such sentence: take another moment. Then write the last shot: the picture and the line (or the silence) that lands it. Then the turn, then the three pushes, then the first picture. If the last shot is only a comment, or a friend would guess it, take another moment from the list.
3. Draft five first pictures, each with its line, and keep the one that makes a stranger need shot 2. Then write the storyboard. Read it twice: once as pictures and bubbles with no sound (still clear? still a little funny?), once aloud with your own voice (would anybody say it like that? where is the pause?). Shot 1 stops a thumb; by second 3 there is a question; every shot changes something; one silent face; music changes or stops at the turn.
4. Write the caption and the reply in the persona's voice. Look at the batch as a whole:
   - no two posts open the same way, start their titles the same way, end with the same move, or share a skeleton (brag, doubt, next morning, "... của anh đó hả" is one skeleton);
   - at most one in three jumps in time with a `note`;
   - @goycoon: mum or grandma speaks in at least half of them. @comtumb: at least half happen in class.
5. If a post states a fact, open the source now and list it in `sources`; otherwise leave `sources` empty.
6. Reread as a Vietnamese 24-year-old on the bus who has seen forty videos already. Would they stop at your first picture? If it needs explaining, sounds translated or teaches something, replace it.

## Output

Only this JSON object:

{"posts": [
  {"format": "one of the assigned formats",
   "idea_id": "id of the chosen row, or empty",
   "topic": "short Vietnamese topic name",
   "category": "short label inside the subject, e.g. food, sleep, grandma, meeting, overtime, objects",
   "why_now": "one line: who sends this to whom",
   "video": {"title": "...", "shots": [
     {"place": "nha", "cam": "close:meo", "cam_move": "push", "music": "sneaky",
      "actors": [{"who": "meo", "at": "right", "mood": "plead", "pose": "pray", "move": "idle", "look": "cam", "holds": ""}],
      "props": [{"what": "toi", "at": "left", "level": "floor", "state": "", "text": "", "face": "", "move": "idle", "size": 1}],
      "say": {"who": "meo", "text": "...", "act": "2-6 English words for the actor", "how": "", "think": false, "off": false},
      "sfx": [], "fx": [], "note": ""}]},
   "text": "the caption",
   "card": "",
   "topic_tag": "the one Threads topic",
   "poll": [],
   "quote_post_id": "",
   "reply": "",
   "sources": []}
]}
