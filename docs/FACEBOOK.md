# Facebook Pages: the connection

Setup only. The engine can read each account's own Facebook Page and has no code that posts there. What kind of videos go on Facebook is the owner's open choice; the rate is 1 a day per account (`config/meta.yaml`).

## State on 29 December 2026

| | A, Goycoon | B, Comtumb |
|---|---|---|
| Facebook Page | exists, owned by the portfolio "Content Engine", category Digital creator | **missing**: Facebook answered "You have created too many Pages recently. Please try again later." |
| Token | stored, never expires, `meta fb-check` says OK | not yet |
| Posts | none | none |

- **Meta app:** "Content Engine Pages", only for Facebook, owned by the same portfolio. Leave "Content Engine" (Threads) and "Content Engine Video" (Instagram) alone. Meta allows no "Facebook" in an app's name.
- **System user:** `pages-publisher`, role Employee. It may create content on the Goycoon Page and manage that one app, nothing else.
- **Permissions:** `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`.
- The Pages are not connected to Instagram, so nothing is shared to them automatically.

## What is left for Comtumb

1. <https://business.facebook.com/settings>, "Pages", "Add", "Create a new Facebook Page". Name `Comtumb`, category Digital creator. If Facebook refuses again, wait; do not keep trying.
2. "System users", `pages-publisher`, "Assign assets", "Facebook Pages", Comtumb, switch on only "Content".
3. "Generate token": app Content Engine Pages, expiry Never, the three permissions above. Copy it; never paste it into a chat.
4. In the `Meta` folder, paste it into the hidden prompt, then check:

```bash
.venv/bin/meta fb-auth B
```

```bash
.venv/bin/meta fb-check
```

## How the commands behave

- `meta fb-auth A|B` finds the account's Page by its name or username, so the Page must keep the handle in one of them. It saves nothing when the Page is the other account's, the match is unclear, or a permission is missing. It stores that Page's own token in `.env` as `FB_<slot>_PAGE_ID` and `FB_<slot>_PAGE_TOKEN`.
- `meta fb-check` only reads. Neither command prints a token.
- `meta push-secrets` does not copy these tokens to GitHub yet: nothing in the cloud uses them.
- To cut access: "System users", `pages-publisher`, "Revoke tokens".

## Before the first post

- **Not verified: whether posts from this app are public.** The app is "Unpublished". Meta says that data made in Development mode [is seen only by people with a role on the app](https://developers.facebook.com/documentation/development/build-and-test/app-modes); whether that holds for this newer kind of app is not stated. Its Publish page asks for a privacy policy URL.
- App Review [is not required](https://developers.facebook.com/documentation/resp-plat-initiatives/individual-processes/app-review) when only people with a role on the app use it.
- Reels on a Page: 9:16, 3 to 90 seconds, at most 30 API posts in 24 hours. [Reels publishing](https://developers.facebook.com/documentation/video-api/guides/reels-publishing)
- System user tokens can last forever; Meta recommends 60 days. The owner chose never. [Tokens](https://developers.facebook.com/docs/business-management-apis/system-users/install-apps-and-generate-tokens)
