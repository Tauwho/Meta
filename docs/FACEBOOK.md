# Facebook Pages: the connection

Connected, and switched off. The hourly cloud publisher can send one Reel a day per account to its own Page, between 12:00 and 14:00 Vietnam time, and sends nothing while `facebook.videos` in `config/meta.yaml` is empty. The owner chose film reviews for both Pages on 29 December 2026 (rules: [POLICY.md](POLICY.md)). They are made in `../ReviewPhim`, still a pilot, and nothing connects them to the publisher yet, so the setting stays empty. They follow [WORKFLOW.md](WORKFLOW.md), like every other post.

**Switching it on:** the film reviews need their own source in `facebook.due` first. For the Threads cartoons instead: set `facebook.videos: threads`, run `meta push-secrets` (it copies the Page tokens to GitHub only then), and push. Then look at the first Reel while logged out of Facebook, to see that the public can. Off again: empty the setting.

## State on 29 December 2026

| | A, Goycoon | B, Comtumb |
|---|---|---|
| Facebook Page | exists, owned by the portfolio "Content Engine", category Digital creator | the same |
| Token | stored, never expires, `meta fb-check` says OK | the same |
| Posts | none | none |

- **Meta app:** "Content Engine Pages", only for Facebook, owned by the same portfolio. Leave "Content Engine" (Threads) and "Content Engine Video" (Instagram) alone. Meta allows no "Facebook" in an app's name.
- **System user:** `pages-publisher`, role Employee. It may create content on the two Pages and manage that one app, nothing else.
- **Permissions:** `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`.
- The Pages are not connected to Instagram, so nothing is shared to them automatically.

## Making a new token (after a leak, or if one stops working)

1. <https://business.facebook.com/settings>, "System users", `pages-publisher`. After a leak press "Revoke tokens" first: it cuts off both Pages, so connect both again.
2. "Generate token": app Content Engine Pages, expiry Never, the three permissions above. Copy it; never paste it into a chat.
3. In the `Meta` folder, paste it into the hidden prompt (`A` or `B`; one token covers both Pages, the command keeps only that Page's own), then check:

```bash
.venv/bin/meta fb-auth B
```

```bash
.venv/bin/meta fb-check
```

## How the commands behave

- `meta fb-auth A|B` finds the account's Page by its name or username, so the Page must keep the handle in one of them. It saves nothing when the Page is the other account's, the match is unclear, or a permission is missing. It stores that Page's own token in `.env` as `FB_<slot>_PAGE_ID` and `FB_<slot>_PAGE_TOKEN`.
- Facebook refuses a second new Page made within a short time ("You have created too many Pages recently"); it worked about 20 minutes later.
- `meta fb-check` only reads. Neither command prints a token.
- `meta push-secrets` copies these tokens to GitHub only while `facebook.videos` is set.
- To cut access: "System users", `pages-publisher`, "Revoke tokens".

## Before the first post

- **Not verified: whether posts from this app are public.** The app is "Unpublished". Meta says that data made in Development mode [is seen only by people with a role on the app](https://developers.facebook.com/documentation/development/build-and-test/app-modes); whether that holds for this newer kind of app is not stated. Its Publish page asks for a privacy policy URL.
- App Review [is not required](https://developers.facebook.com/documentation/resp-plat-initiatives/individual-processes/app-review) when only people with a role on the app use it.
- Reels on a Page: 9:16, 3 to 90 seconds, at most 30 API posts in 24 hours. [Reels publishing](https://developers.facebook.com/documentation/video-api/guides/reels-publishing)
- System user tokens can last forever; Meta recommends 60 days. The owner chose never. [Tokens](https://developers.facebook.com/docs/business-management-apis/system-users/install-apps-and-generate-tokens)
