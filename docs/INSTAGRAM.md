# Posting the same cartoons to Instagram

The code is ready and switched off by the absence of tokens. Once an account has one, every cartoon that goes out on Threads is sent to that account's Instagram as a Reel in the same publisher run. Threads always goes first, and an Instagram problem never holds it up.

About 20 minutes for both accounts. Only you can do steps 1 to 4: they need your logins, and tokens must never be pasted into a chat.

## Setup

**1. Make both Instagram accounts professional and public.** In the Instagram app, on each account: Settings, "Account type and tools", "Switch to professional account", pick Creator (free, reversible). Then Settings, "Account privacy", Private off. The API refuses personal accounts, and the setup page needs a public one.

**2. Add Instagram to the Meta app you already have.** Open <https://developers.facebook.com/apps>, choose "Content Engine", and add the Instagram product (in newer dashboards: "Use cases", "Add use cases", the one about managing content on Instagram). Open "API setup with Instagram login". Make sure the permissions `instagram_business_basic` and `instagram_business_content_publish` are listed.
   If Instagram cannot be added there, the app is the wrong type: create a second app of type Business, add Instagram to it, and use that one. Nothing else changes, because the engine only needs the tokens.

**3. Connect the accounts and create the tokens.** On that same page, under "Generate access tokens", add @goycoon's Instagram account and log in, then do the same for @comtumb. If the page asks for a tester role first: App roles, Roles, add the account as Instagram Tester, then accept the invitation in that account's Instagram settings under "Website permissions", "Apps and websites", "Tester invites". Press "Generate token" next to one account and copy it.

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

**6. Let the cloud publisher read them.** In `.github/workflows/publish.yml`, step "Write .env from secrets", add four lines under `env:`

```yaml
          IG_A_TOKEN: ${{ secrets.IG_A_TOKEN }}
          IG_A_USER: ${{ secrets.IG_A_USER_ID }}
          IG_B_TOKEN: ${{ secrets.IG_B_TOKEN }}
          IG_B_USER: ${{ secrets.IG_B_USER_ID }}
```

and a second `printf` at the end of its `run:` block:

```yaml
          printf 'IG_A_TOKEN=%s\nIG_A_USER_ID=%s\nIG_B_TOKEN=%s\nIG_B_USER_ID=%s\n' \
            "$IG_A_TOKEN" "$IG_A_USER" "$IG_B_TOKEN" "$IG_B_USER" >> .env
```

With empty secrets these lines do nothing, so they can go in before the tokens exist.

**7. Check.** After the next cartoon, the publisher log says `A: Instagram has <post id>`. Look at the Reel in the app: sound, cover, caption.

If Threads is set to share posts to Instagram automatically, switch that off, or every cartoon appears twice.

## How it behaves

- Only cartoons, never the old text posts. A video older than 12 hours on Threads is skipped, so the first day does not dump a backlog.
- Caption: the Threads caption plus up to three hashtags (the topic, `#hoathinh`, the character's name). The first reply is not copied: commenting needs a further permission.
- It never posts twice. The upload's id is saved before publishing, and after a lost answer the engine asks Instagram what happened instead of sending again.
- Three refusals and that video is left alone. Threads is unaffected.
- The daily run renews the tokens (they last 60 days) together with the Threads ones.
- The AI label follows `publish.ai_label`: off for both.
- To stop: `instagram: enabled: false` in `config/meta.yaml`.
- `meta delete` removes a post from Threads only. Delete the Reel in the Instagram app.
- Instagram numbers are not read yet, so the writer still learns from Threads alone.

## What Meta's documentation says (read 28 December 2026)

- Publishing works for professional accounts through `graph.instagram.com`; Standard Access is enough for accounts you own and have added to the app, so no App Review. [Business login](https://developers.facebook.com/docs/instagram-platform/instagram-api-with-instagram-login/business-login)
- A token created in the dashboard lasts 60 days and can be renewed once it is 24 hours old. [Get started](https://developers.facebook.com/docs/instagram-platform/instagram-api-with-instagram-login/get-started)
- At most 100 API posts per account in 24 hours (the same page also says 50 for carousels); we send about 5. [Content publishing](https://developers.facebook.com/docs/instagram-platform/content-publishing)
- Reels: MP4, H.264, AAC up to 48 kHz, 23 to 60 frames a second, 3 seconds to 15 minutes, up to 300 MB. Ours are 24 frames a second and 5 to 18 seconds. [Media reference](https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-user/media)

Not tested: a real upload, because no token exists yet. Menu names come from Meta's pages and move often.
