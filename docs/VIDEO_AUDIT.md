# What was wrong with the first cartoons (audit, 28 December 2026)

Eleven rendered cartoons, looked at frame by frame and measured. Ranked by how many viewers I think each problem costs; the order is judgement, because no watch time could be read yet. **M** = measured, **S** = sourced, **J** = judgement.

The voiced format on the right-hand side went live on 29 December 2026 (post ids from `20261228T185853` on). Compare numbers before and after that point, not across it. A second change followed on 29 December 2026: voices by VoxCPM2, tighter pauses, scenes instead of reports (`RESEARCH.md`, last section).

| # | Problem | What we saw | Fix |
|---|---|---|---|
| 1 | **Nothing to stop for** | Every video opens on small full-length figures standing calmly in a room (M). Instagram itself counts who leaves within 3 seconds as the skip rate (S). | Shot 1 is a big face or something wrong, already speaking or moving. A calm, dark or empty first picture is refused. |
| 2 | **Flat middle** | One framing for the whole video; 27-85 % of all quarter seconds change under 2 % of the picture; up to 2.25 s with nothing moving (M). | 6-10 shots, at least 3 framings and a close-up, never the same framing twice in a row, no shot over 3.8 s. |
| 3 | **The punchline is told, not shown** | The garlic floats beside a fridge that never opens; endings sink or float on plain colour (M, J). | The camera goes inside the fridge; the cake is eaten in one bite; a silent face after the turn; drawn things instead of emoji. |
| 4 | **Some jokes are weak** | "Họp phụ huynh về giờ ngủ": objects only complain. "Cục sạc" (old): nobody brags, so nobody is proved wrong. "Đi cùng hướng": the title tells the whole joke (J). | The writer must set up, turn and answer the first line; the reviewer rejects a weak opening, a flat middle or a last line that only comments. |
| 5 | **Hardly audible, always the same tune** | -25.5 to -30.5 LUFS, 11 to 16 dB below the TikTok engine's -14; one six-note loop per account that ignores the story (M). | Master to -14 LUFS, true peak at most -1.5 dBTP; eight moods that change or stop at the turn; 31 effects tied to actions. |
| 6 | **Words in the wrong place** | The title stays all video and often gives the joke away; notes at y 1556-1632 lie under Instagram's caption by the strict guides; an empty bubble after a cut (M; the guides are third-party, S). | All words inside x 65-1015, y 272-1246; the title leaves once read; bubbles are readable at once and darken with the voice. |
| 7 | **No voices** | 2-4 lines per video, spoken by beeps (M). Our own comparison found that voices did not separate hits from the rest (S), so this is the owner's choice, not a proven fix. | Every character has its own local voice; every line is checked by speech recognition, twice. |
| 8 | **Nobody to send it to** | Several say "this happens", not "this is you" (J). | The writer names who gets it and why; the reviewer rejects what has no such person. |
| 9 | **We could not learn** | No Instagram numbers were stored; the token lacks `instagram_manage_insights` (M). | `meta track` stores watch time and skip rate as soon as the permission is there (`INSTAGRAM.md`). |

Not used, because no source could be traced: "hook rate" percentages and "X % watch without sound" figures.
