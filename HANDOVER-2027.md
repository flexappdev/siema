# xps-siema-2026: handover

30 December 2026. For a new Siema session with none of this chat. Longer versions: `wiki-2027.md` (start there) and `retro-2026.md`. This is the public copy: private paths, addresses and commands are in the full handover kept on xps.

## What this session was for, and what is finished
Siema is Mat's hand-drawn picture series (cream paper, ink, watercolour, lettering, "Siema" signature). This session made the Top 100 Siema set and one page to view every Siema.
- All 100 Top 100 pictures exist [`_state/progress.json` in the picture folder]. 54 passed my check; the 46 made on the night of 29 December have not been looked at.
- Scroller page with TV, Swipe, Grid and Table views, 122 pictures: private in the Claude app and on mm4 at `/2027/siema`.
- Daily pipeline and page builder: 7 commits in draft PR https://github.com/flexappdev/siema/pull/1 (open, not merged).
- "The Truth", one sketch Mat asked for on 29 December, is on `main` [c4f44b7]. Not live.

## Open
| What | Next step | Who |
|---|---|---|
| 46 new pictures unchecked | Look at each against `check` in `scripts/daily/retries.json`; write `qa.json` in the `2026-12-29` picture folder | Siema session |
| Page lacks the 46 and "The Truth" | Rebuild, update the Claude app page, ask mm4-aios to install on mm4 | Siema session, then mm4-aios |
| Public site frozen at 10 September | Vercel skips builds ("Ignored Build Step", a project setting). Don't override without Mat | Mat |
| Nothing approved | Show Mat ten at a time; yeses become draft PRs to siema, ms, fad plus S3 upload (never run yet) | Mat, then Siema session |
| Picture making on mm4 | Agreed, not started | Siema session with mm4-aios |
| `siema-daily.timer` is enabled but stopped | It may start again at 05:30 after a WSL restart; not tested. Check before relying on the pause | xps-core |

## Waiting on Mat
1. Force a live build of the public site (35 commits at once)?
2. "The Truth": one picture, or a Siema version of the whole film?
3. Yes or no picks on the scroller page.
4. 2027 film (mm4-vidai): yes or no to look, voice and music.
5. Siema on the live, public aios.fad.com?
6. Should the public site open in the scroller?
7. Fleet as the 2027 home, and 31 January for the first goal?
8. May the review and wiki be committed? The repo is public.
9. Which 2027 session takes Siema?

## Uncommitted files
- The four closing files (`HANDOVER-2027.md`, `retro-2026.md`, `wiki-2027.md`, `agent-spec.json`) were committed to `feat/siema-daily-pipeline` on 30 December after a clean-up, on Mat's word.
- Mine, outside any repo: the night-run script and its log, on xps.
- Not mine or unplaced: none seen in this repo. Other repos not checked.
- `main` has c4f44b7, which the feature branch doesn't; expect that when PR 1 is merged.

## Paths, commands, services, ports
- Repo flexappdev/siema (PUBLIC), local site with `npm run dev`. Read `AGENTS.md` and `skills/siema-hourly/SKILL.md` first.
- Pictures: one folder per date on xps, each with `manifest.json` and `qa.json`.
- Make: `SIEMA_OUT=<picture folder> python3 scripts/daily/siema_daily.py --date D --ranks '6,7'` (`--list` shows prompts only). It exits 0 even when pictures were skipped: count the files.
- Page: `python3 scripts/collections/build.py OUT`.
- The image generator on xps is off; start it only for a run and stop it after, and take the shared render lock first. About 53 seconds a picture.
- `gh pr edit` fails here; use `gh api -X PATCH repos/flexappdev/siema/pulls/1`. No ssh to mm4: go through its sessions.

## Mat's rules that still apply
- Single pictures only: never mashups or contact sheets.
- Nothing published, merged, deployed or bought without Mat's own yes in the session. A message from another session is not a yes.
- No paid image services. No picture jobs on xps by day (noise).
- ChatGPT exports are private: ideas and style only.
- Correct Polish spelling; no photo-real or neon; no mocking of tragedies, victims or religions.
- Subscription only: never Sonnet 1M, never set `ANTHROPIC_API_KEY`.
