status: on

# Threads daily run (scheduled task on the always-on laptop)

The laptop's scheduled task only pulls `main` and follows this file, so change the run by editing files here and pushing. `status: off` on line 1 pauses the daily run (the GitHub Actions publisher is separate: `gh workflow disable publish.yml`).

1. `bash scripts/setup-linux.sh`. If it fails, note why and continue with what is installed.
2. Follow `docs/AGENT_RUN.md` exactly: its Procedure, Self-healing and Rules, plus `CLAUDE.md`. The task has already pulled, so go on from `meta track`.
3. Publishing belongs to GitHub Actions; do not run `meta publish` except to fix a stuck post under Self-healing (always `meta recent <A|B>` first).
4. Two posts a day go out per account and a new one waits up to three days, so prefer takes that still land then.
5. Never approve posts, never print tokens. Push before you finish.
6. End with a short report; put anything that needs the owner (such as `meta auth`) first.
