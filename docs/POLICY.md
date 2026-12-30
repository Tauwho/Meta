# Publishing policy

The engine posts short original cartoons to a Vietnamese audience (since 28 December 2026; before that, news and text posts). These rules keep the accounts alive and out of legal trouble. They are enforced in three places: `prompts/system.md` (hard rules the writer and reviewer follow), the review job (fact-check + reject), and code (`posts.py`: 500-character limit, no links in post text, at least one source URL for `news` posts, topic de-duplication across both accounts and TikTok, off-limits words per account, storyboard checks, 36-hour expiry; `quality.py`: no video goes out without a passed check of its sound, speech and picture).

## Why each rule exists

| Rule | Reason |
|---|---|
| `news` posts: facts checked against an opened source, sources kept per post; `take` posts state no specific facts | Vietnam fines and can prosecute spreading false information online (Cybersecurity Law 2018, Decree 15/2020 as amended, Decree 147/2024). Trend content is where false claims spread fastest. |
| No politics, state affairs, sovereignty, religion, ethnicity. Exception (owner choice 2026-11-27): account B may cover international politics, wars and geopolitics, factually; never Vietnam's own politics, state or sovereignty. Wider exception (owner choice 2026-11-28, owner accepts the legal risk): account A may also cover Vietnam's own politics, government, policy and leaders, strictly factual, all sides fair, no insults, no calls to protest, no rumours about officials | Same laws; these are the highest-risk categories. Foreign politics carries less risk than Vietnamese state affairs, but is still judged by Vietnamese law. Domestic political posts from a phone-verified account can bring account locks, fines or Penal Code charges (Art. 117, 331) on the account holder; account A runs that risk by owner choice. |
| **News and politics are off on both accounts** (`share: 0` on the `tin` formats, since 2026-12-28). The two exceptions above apply only if the owner switches `tin` back on | The accounts are cartoon characters now; the exceptions stay written down so that switching back is one line. |
| Cartoons are openly cartoons: original characters, no real people, brands, logos or existing characters, nothing shown as a real event | Copyright; Decree 142/2026 requires labels on AI content that imitates real people or events; Vietnamese Threads users punish fake-real AI clips. |
| `publish.ai_label` sets Threads' "made with AI" label on every post. Off by default, owner's choice | The scripts are written by a model; the drawings are made by code. |
| No targeting private people, minors, victims; no appearance mockery | Meta Community Standards (bullying and harassment) and basic decency; the fastest way to get reported. |
| No medical, legal, investment, gambling, crypto or loan content | Meta regulated-goods and fraud policies; "money tips" accounts get flagged. |
| Voices are invented by VoxCPM2 from our own written descriptions, on our own machine. Its [model card](https://huggingface.co/openbmb/VoxCPM2) puts code and weights under Apache-2.0, "free for commercial use" (read 29 December 2026). The model can copy a voice from a clip; the only clips it ever gets are the ones it invented itself. No cloned voice of a real person, no imitation of a known one, no copy of another product's voices, no Microsoft Edge voices (no published commercial terms). The card asks to label AI-generated content clearly: `publish.ai_label` is the switch, the owner's choice | A voice belongs to a person; a licence that does not say yes is a no. |
| Stories are narrated by two preset voices of VieNeu-TTS v3 Turbo (Kim Thanh, Đức Trí), Apache-2.0, on our own machine: the narrators of our TikTok accounts (owner choice 2026-12-29). Everything else in the row above still holds | Same reason; one narrator per account is also how people recognise it. |
| Music and effects are computed by `sound.py`; no samples, no songs, no sound libraries. Anything added later needs its licence written here first | Nothing to license, nothing to be muted for. |
| Own words, own characters, own music only; credit a source in the reply when a fact is stated | Copyright, and Threads ranks original commentary above reposted headlines. |
| **Exception, Facebook Pages only** (owner choice 2026-12-29): the Goycoon and Comtumb Pages may carry short film reviews made in `../ReviewPhim`, with clips and the people in them. Every film needs a complete rights record first, showing it is free in both Vietnam and the United States, or the owner's written licence; no record, no video. At least half the lines are our own comment, joke or opinion, not the plot retold. Name the film, year and director. Our own voice and music; never the film's music. **Drawn reviews** (owner choice 2026-12-29): a film we hold no rights to may be reviewed with our own drawings only. Nothing of the film is shown or heard: no clip, still, poster, logo, costume, character design or actor's likeness. The record says `"drawn": true`, lists every fact with its source and the last day the figures hold (`good_until`); the video says the drawings are ours, never claims we saw a film we did not see, and never suggests the studio is involved. A complaint takes the video down. Threads, Instagram and TikTok stay cartoons only | Copyright, and Meta lowers the reach of videos that only narrate what is on screen. |
| Official Threads and Instagram APIs only (the same cartoon goes to both, each on its own account); no automated likes, follows or replies to others; the two accounts never interact | Meta's inauthentic-behaviour policy. Automating engagement or running accounts that boost each other is what gets accounts banned. |
| No person approves each post (`publish.require_approval: false`, owner's choice); a separate review job and the checks in `quality.py` decide. Setting it to `true` brings `meta approve` back | A wrong post can go live, so anybody on the team can ask for a stop at any time ([WORKFLOW.md](WORKFLOW.md#stop-a-post)). |
| Two posts a day per account, at most one per publisher run, at least 120 minutes apart ([schedule](WORKFLOW.md#schedule)) | Looks human, stays far below the API's 250-posts-per-day limit. |

## Not allowed, ever

- Buying followers or engagement, follow-for-follow, giveaways that require follows.
- Selling or transferring the account (Instagram/Threads Terms of Use forbid it).
- Location spoofing (VPN) to make the account look Vietnam-based.

## Account warm-up

Account B (@comtumb) was suspended on 2026-11-26 before it was ever connected to the API (appeal pending), so new accounts get flagged even without automation. Before automating any new account:

1. Use it by hand for 1-2 weeks: complete the profile, follow and like real accounts in the niche, reply to a few posts, post 3-5 times manually.
2. Then automate at most 2-3 posts a day for the first month; raise slowly only while nothing gets flagged.
3. Never appeal repeatedly, switch VPN/locations, or create a replacement account while a suspension is open (that looks like ban evasion).
