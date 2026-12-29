# Research notes (2026-11-26)

## Threads API

- Official, free. Publishing is two calls: `POST /{user-id}/threads` (container) then `POST /{user-id}/threads_publish`. A reply is the same with `reply_to_id`.
- Limits per profile per rolling 24 h: 250 posts, 1,000 replies, 100 deletes. Posts are 500 characters.
- Insights: `GET /{media-id}/insights?metric=views,likes,replies,reposts,quotes,shares`.
- Keyword search of public posts needs `threads_keyword_search` approval (App Review); without it only your own posts are searchable. Trends therefore come from Google Trends + news RSS instead.
- Tokens: short-lived (1 h) -> long-lived (60 days) via `th_exchange_token`; refresh with `th_refresh_token` once at least 24 h old.

## This repo's Meta app

- App "Content Engine", app id 4949758248504156, Threads App ID 1219331693984614, unpublished (development mode), no business portfolio.
- Permissions: threads_basic, threads_content_publish, threads_manage_insights, threads_manage_replies, threads_read_replies. Redirect `https://localhost/`.
- Account A @goycoon is a Threads Tester. For account B: App roles -> Add People -> Threads Tester -> accept under Threads Settings -> Account -> Website permissions -> Invites, then `meta auth B`.

## Monetising in Vietnam

- Threads pays no creator money in Vietnam (the bonus programme was invite-only and US-first).
- Realistic income: Shopee / Lazada / TikTok Shop affiliate links in replies (Shopee reportedly wants about 2,000 followers and a 28-day-old account), brand deals once there is a niche audience, sending traffic to your own product or community.
- Selling an account breaks the Instagram/Threads terms.

## Trend sources that work from this machine

Google Trends daily RSS for VN, VnExpress (tin nổi bật, giải trí), Kenh14, Thanh Niên, Tuổi Trẻ, GenK. Reddit RSS is blocked.

## Video on Threads (added 2026-12-28)

- `media_type=VIDEO` + public `video_url`: MP4/MOV, H.264, AAC up to 48 kHz, 23-60 fps, `moov` first, no edit list, up to 5 minutes and 1 GB; 9:16 recommended. Polls and link previews do not work with video.
- `is_made_with_ai` works on video. From 2027-03-22 only public, 18+ profiles can use the API.
- Hosting: jsDelivr serves the media repo's MP4s as `video/mp4`, linked by commit (`media.py` says why).
- Market findings, plan and test targets: `../THREADS_REVAMP_PLAN.md` on the owner's laptop.

## Voices, sound and measuring (added 2026-12-29)

What was wrong with the first cartoons: `VIDEO_AUDIT.md`.

| Part | What we use | Licence |
|---|---|---|
| Voices | VoxCPM2, voices invented from our descriptions, on our CPU | Apache-2.0, code and weights, commercial use allowed: [model card](https://huggingface.co/openbmb/VoxCPM2), read 2026-12-29 |
| Hearing the lines back | Whisper small through faster-whisper | MIT: [model card](https://huggingface.co/Systran/faster-whisper-small) |
| Music and effects | computed by `sound.py` | ours |

- **Loudness** -14 LUFS and at most -1.5 dBTP is common practice, the same as our TikTok engine. Neither Threads nor Instagram publishes a number.
- **Safe zone:** neither publishes one for organic posts that we could find. We keep words inside 14 % from the top, 35 % from the bottom and 6 % from the sides, the strictest set of figures in circulation ([one](https://www.socialync.io/tools/safe-zones/instagram-reels), [two](https://www.lilachbullock.com/instagram-reels-safe-zone/)).
- **Watch time and skip rate** exist only on Instagram ([reference](https://developers.facebook.com/documentation/instagram-platform/reference/instagram-media/insights)); Threads has no watch-time metric.

## Why VoxCPM2 and this pace (added 2026-12-29)

- **Pace, measured:** our first 22 voiced cartoons spoke 3.5 syllables a second with 46 % of the gaps over 1 s; bursts of speech in four Vietnamese hits (5.5 to 11.9 million views, from YouTube's automatic captions, so approximate) ran at about 5.1. Normal reading speed is 5.2 ([Pellegrino 2011, table 1](https://www.gwern.net/doc/cs/algorithm/information/2011-pellegrino.pdf)). Over a whole video the hits do not talk more than we do: fast bursts, then room.
- **Voices, measured on the same 30 lines:** VieNeu needed more than 1.2 times speeding up in 15 lines (up to 1.45), VoxCPM2 in 9 (up to 1.25); letter errors 2.8 % and 3.2 %; the character was recognisable from the sound in 27 and 30 of 30. VoxCPM2 moves its pitch less (7.9 against 10.4 semitones), so it may sound flatter.
- **Accent, measured:** the South says d/gi like y, the North like z, and z hisses. Of 25 VieNeu presets the Northern ones hiss 33 ms or more per d/gi (one exception), the Southern ones under 26 (one exception: Đức Trí, 86). VoxCPM2 follows "Southern accent" only on some tries, so every voice in the cast was chosen from several and measures under 11.
- **Not verified:** nobody has measured whether any of this changes watch time or shares.
