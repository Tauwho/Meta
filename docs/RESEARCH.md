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
| Voices | VieNeu-TTS v3 Turbo with its preset voices, on our CPU | Apache-2.0, presets included, commercial use allowed: [model card](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo), read 2026-12-28 |
| Audio codec of that model | MOSS-Audio-Tokenizer-Nano (ONNX) | Apache-2.0: [model card](https://huggingface.co/OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX) |
| Hearing the lines back | Whisper small through faster-whisper | MIT: [model card](https://huggingface.co/Systran/faster-whisper-small) |
| Music and effects | computed by `sound.py` | ours |

- **Loudness** -14 LUFS and at most -1.5 dBTP is common practice, the same as our TikTok engine. Neither Threads nor Instagram publishes a number.
- **Safe zone:** neither publishes one for organic posts that we could find. We keep words inside 14 % from the top, 35 % from the bottom and 6 % from the sides, the strictest set of figures in circulation ([one](https://www.socialync.io/tools/safe-zones/instagram-reels), [two](https://www.lilachbullock.com/instagram-reels-safe-zone/)).
- **Watch time and skip rate** exist only on Instagram ([reference](https://developers.facebook.com/documentation/instagram-platform/reference/instagram-media/insights)); Threads has no watch-time metric.
