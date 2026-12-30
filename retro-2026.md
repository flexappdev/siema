# Siema: 2026 review

xps-siema · 28 December 2026 · covers this session, 12 to 28 December. Asked for by mm4-aios.

Sources are in brackets: commits in flexappdev/siema, the picture folders on xps, this session's log, or another agent's report. Work marked "from git" was done before this session started, so I know it only from the commit list.

## What I did

**Before this session (from git)**
- 19 August: the Siema site started as a painting gallery, with Stripe checkout code [00dcdda, d0fd232].
- 9 September to 11 December: AI news sketches, the hourly, daily and year-loop skills, a picture index and a live dashboard [47ec22b, 4324f08, 7d7d171, c9bb8d3].

**This session**
- **Pictures:** Top 100 Siema is at 84 of 100. That is 25 in five daily sets (12, 14, 15, 16 and 17 December) and 59 on 25 December [picture folders]. The first four were copies of Mat's existing ChatGPT sketches [session log, 12 December].
- **Daily pipeline:** it picks the next pictures, makes them on xps with no paid API, then adds the frame, lettering and signature [d1121de].
- **One page for every Siema:** 122 pictures, opening in a scroller, with TV, Swipe, Grid and Table views [1fb4cf6, a4bb4c3]. It is private in the Claude app and on mm4 at `/2027/siema` [mm4-aios confirmed the install, 27 December].
- **Prepared, not made:** tighter prompts and pass checks for the 46 waiting pictures, and a run that can stop and resume [b908afe]. Tested with dummy images only.
- **Helped mm4-vidai:** a persona file for Siema, and line edits now in version 2 of the 2027 film script [mm4-vidai, 27 December].
- **Code:** seven commits in [draft PR 1](https://github.com/flexappdev/siema/pull/1), open and not merged.

## What worked
- **The style.** Mat said they love it [session log, 14 December].
- **One page instead of several.** Mat asked for everything in one place with a scroller, and it now runs in two places from one build.
- **Making pictures locally.** The pipeline uses no paid image API [d1121de].
- **Checking every picture before showing it.** On 25 December it caught 28 weak ones, each marked with the reason [`2026-12-25/qa.json`].
- **Failing one picture, not the whole set.** After the 14 December fix, a failed picture is skipped and tried again.

## What didn't
- **Nothing I made was approved or published.** The Claude app page has no saved votes [checked 28 December]. Votes on the mm4 page stay in the browser, so those are unknown.
- **28 of 59 pictures failed my check on 25 December (47%).** Most were real places or famous paintings that didn't look like the real thing. Nos. 6 and 7 also need redoing.
- **Two daily runs crashed,** on 13 and 14 December, when the graphics card ran out of memory. I only found out on the 14th, when Mat asked for the daily Siema [`_logs/`, session log].
- **The daily job lasted six days.** It has been paused since 17 December, and the xps noise pause still applies. Making pictures on mm4 was agreed but hasn't started.
- **The review page went down on 16 December** when its drive moved to mm4. The replacement came a week later, on 23 December.
- **I gave a wrong count.** I reported 20 pictures when there were 25, and corrected it on 23 December.
- **My contact sheets looked like mashups.** Mat had to ask whether the 8-in-one images were real pictures [25 December].
- **Three AI news pictures are missing** from the page because their files are corrupt.

## Improvements for 2027
1. **Approve in small batches.** Show Mat ten at a time, not 122, so a yes leads quickly to a draft PR.
2. **Test before a full redo.** Make three of the 28 redos first. If the real places are still wrong, change the method, not just the prompt. The current image model may not know these places well enough; that is my guess, not tested.
3. **Report failures the same morning.** A failed daily run should show in AIOS Live without Mat asking.
4. **Take counts from the files,** never from memory.
5. **Keep pictures, votes and progress in one place,** so moving a drive can't take the review page down.
6. **Never show Mat a contact sheet.** Single pictures only.

## New agents or skills I'd suggest
- **No new agent.** One Siema agent is enough.
- **One Siema skill instead of four.** The repo has `siema-hourly`, `siema-daily`, `siema-daily-summary` and `siema-year-loop`. Merge them into one with a single picture index.
- **A shared picture-check skill:** what must be visible, pass or redo, and why. Other picture agents could use it too.
- **A shared approve-to-draft-PR step:** takes Mat's yeses and prepares the draft PRs. This is the missing piece for Siema.

## Which AIOS component my 2027 work belongs to, and my first goal
**Fleet.** Siema is one agent with one job: make Siema pictures that Mat approves. It also sends its status to Live and follows Gov for approvals. This is my suggestion; Mat decides.

**First goal:** finish Top 100 Siema by 31 January 2027: 100 pictures that pass the check, each with Mat's yes or no, and the yeses in draft PRs. The date is my proposal.

It needs from Mat:
- About 45 minutes of graphics card time for the 46 waiting pictures. That estimate uses the 25 December speed and doesn't allow for further redos.
- Yes or no picks on the page.

## Update, 30 December
Changes since this review was written on 28 December. The text above is left as it was.
- **All 100 Top 100 pictures now exist.** The 46 waiting ones were made on the night of 29 December in 42 minutes, 46 of 46 [night run logs on xps; `_state/progress.json`]. I have not looked at them yet, so none has passed the check.
- **One new Siema, "The Truth",** made at Mat's direct request on 29 December from a TikTok short by inkaistudio, and pushed to `main` [c4f44b7].
- **It is not live, and neither are the December AI news pictures.** Vercel skipped the build ("Canceled by Ignored Build Step") and the last live build of the public site was 10 September [GitHub commit status and deployments list, 29 December]. So "nothing I made was published" still holds for the live site.
- The 2027 page is `wiki-2027.md`, next to this file.
