# Posting the same cartoons to Instagram

Live on both accounts. Every video that goes out on Threads is sent to that account's Instagram as a Reel in the same publisher run. An account without a token is skipped; the setup below is for connecting one again. Threads always goes first, and an Instagram problem never holds it up.

About 30 minutes for both accounts. Only you can do steps 1 to 3: they need your logins, and tokens must never be pasted into a chat.

## Setup

**1. Make both Instagram accounts professional and public.** In the Instagram app, on each account: Settings, "Account type and tools", "Switch to professional account", pick Creator (free, reversible). Then Settings, "Account privacy", Private off.

**2. Create a separate Meta app for Instagram, owned by a business portfolio.** Leave "Content Engine" alone: it runs the live Threads posting, and its Instagram setup tab only asks for a portfolio until one is connected. A separate app keeps any mistake away from Threads.
   - At <https://business.facebook.com> create a business portfolio if you have none (free).
   - At <https://developers.facebook.com/apps> press "Create app". Use case: "Manage messaging & content on Instagram". When it asks for a business portfolio, choose yours. No App Review and no publishing needed.

**3. Create the tokens.** In the new app: "Use cases", "Customise", then **"API setup with Unified login"** in the left menu.
   - "Configure your app": "Create new configuration". Token expiration: **Never**, if it offers the choice. Permissions needed: `instagram_basic`, `instagram_content_publish` and, to read watch time and skip rate, `instagram_manage_insights` (Meta also forces `instagram_manage_messages`; the engine does not use it). Remove the ads permissions with "Edit permissions". Press "Use this configuration". If a redirect URL is required, enter `https://localhost/`.
   - "Generate access tokens": "Add account" for @goycoon and for @comtumb. Accept each invitation on instagram.com, logged in as that account: Settings, "Website permissions", "Apps and websites", "Tester invites".
   - Press "Generate token" next to @goycoon, log in, pick a portfolio and the Instagram account, and copy the token: it is shown only once. If you share both accounts in that login, the one token works for both.
   - Skip webhooks and App Review.

**4. Give each token to the engine**, in a terminal in the `Meta` folder:

```bash
.venv/bin/meta ig-auth A
```

Paste @goycoon's token (it stays invisible) and press Enter. It prints which Instagram account the token belongs to and refuses the other account's token. Then the same for @comtumb:

```bash
.venv/bin/meta ig-auth B
```

**5. Copy the tokens to the cloud publisher:**

```bash
.venv/bin/meta push-secrets
```

**6. Check.** After the next cartoon, the publisher log says `A: Instagram has <post id>`. Look at the Reel in the app: sound, cover, caption.

If Threads is set to share posts to Instagram automatically, switch that off, or every cartoon appears twice.

## How it behaves

- Only cartoons, never the old text posts. A video older than 12 hours on Threads is skipped, so the first day does not dump a backlog.
- Caption: the Threads caption plus up to three hashtags (the topic, `#hoathinh`, the character's name). The first reply is not copied: commenting needs a further permission.
- It never posts twice. The upload's id is saved before publishing, and after a lost answer the engine asks Instagram what happened instead of sending again.
- Three refusals and that video is left alone. Threads is unaffected.
- A token set to never expire needs no care. If the configuration only allows 60 days, make a new token and run step 4 again before it ends; the engine does not renew this kind.
- The AI label follows `publish.ai_label`: off for both.
- To stop: `instagram: enabled: false` in `config/meta.yaml`.
- `meta delete` removes a post from Threads only. Delete the Reel in the Instagram app.
- `meta track` reads each Reel's views, reach, likes, comments, shares, saves, average watch time and skip rate, and stores them with the post (`ig_insights`, and `ig48` once the post is 48 hours old). The writer sees the medians per format. Without the permission below it says so once and goes on with the Threads numbers.

## Watch time and skip rate: one permission is missing

Checked on 28 December 2026 with both live Reels: Instagram answers `(#10) Application does not have permission for this action`. The token has `instagram_basic`, `instagram_content_publish` and `instagram_manage_messages`; reading numbers needs **`instagram_manage_insights`** as well. Only you can add it:

1. In the Meta app: "Use cases", "Customise", "API setup with Unified login", "Edit permissions", add `instagram_manage_insights`, save the configuration.
2. "Generate token" again, log in, tick both Instagram accounts, copy the token.
3. In the `Meta` folder: `.venv/bin/meta ig-auth A`, `.venv/bin/meta ig-auth B` (the same token if it covers both), then `.venv/bin/meta push-secrets`.
4. `.venv/bin/meta track` should now end with a number of Reels.

What the numbers mean ([Meta's reference](https://developers.facebook.com/documentation/instagram-platform/reference/instagram-media/insights)): `ig_reels_avg_watch_time` is the average time played; `reels_skip_rate` the share of first views that left within 3 seconds, marked by Meta as estimated and still in development. Both can take 48 hours to appear.

## What Meta's documentation says (read 28 December 2026)

- New apps can only use the Instagram API with Unified Login; the older "Instagram login" setup is closed to them. [Migration guide](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-instagram-login/migration-guide)
- The setup tab appears only for an app owned by a business portfolio that uses Facebook Login for Business, which new apps with this use case do automatically. Standard Access covers accounts with a role on the app. [Get started](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-unified-login/get-started)
- Token expiry is chosen in the configuration. [Authentication](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-unified-login/authentication)
- At most 100 API posts per account in 24 hours (the same page also says 50 for carousels); we send 2. [Content publishing](https://developers.facebook.com/docs/instagram-platform/content-publishing)
- Reels: MP4, H.264, AAC up to 48 kHz, 23 to 60 frames a second, 3 seconds to 15 minutes, up to 300 MB. Ours are 24 frames a second and 5 to 18 seconds. [Media reference](https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-user/media)

Not tested: a real upload, because no token exists yet. Menu names come from Meta's pages and move often.
