# Submission — the three items to turn in

Items 2 and 3 are the ones only you can produce: they must be **your voice**,
and Video 2 must show **your face**. Everything else in this repository is
ready. Do these in order.

## 1. GitHub repository link

The repository is initialised locally with a commit history. Publish it:

```bash
cd ist356-final-project
git status                       # should be clean
git log --oneline                # the development history to show in Video 2
git remote add origin https://github.com/<your-username>/ist356-final-project.git
git branch -M main
git push -u origin main
```

Create the repo on GitHub first (empty, no README, no licence), then paste the
URL above. Verify on github.com that you can see:

- `README.md` with the project description, run instructions, data sources and
  the **AI use statement**;
- `aircast/`, `app.py`, `tests/`, `data/raw/`, `data/output/`, `data/figures/`;
- `history/` with the three earlier attempts, **and** a non-trivial commit
  history (`git log --oneline`).

> This repository's **local** git identity is `Lawrence <fliu29@syr.edu>`
> (`git config --local user.name` / `user.email`), and every commit in the
> history was rewritten to that author and committer. Your global git config
> is untouched, so other repositories keep whatever identity they used
> before. Verify with `git log --format='%an <%ae> | %cn <%ce>'`.

## 2. Video 1 — Overview & Demo (≤ 3:00)

Record the screen with narration following `VIDEO_1_OVERVIEW.md`. It contains
the timed run-of-show, the exact three commands, and the interpretation lines.
Suggested recording tools: Zoom (share screen + record), OBS, Panopto, or
Windows Game Bar.

Upload as **unlisted YouTube**, **Panopto**, or **OneDrive / Google Drive with
"anyone with the link can view"**. Open the link in a private/incognito window
to confirm it plays without asking for access.

## 3. Video 2 — Reflection (≤ 7:00)

Camera ON, picture-in-picture with your screen, your own words, no script.
Use `VIDEO_2_REFLECTION.md` as talking points only — do not read it aloud.
It covers all five required parts with time codes and four code-walkthrough
sections with exact file:line references.

Same upload/permission check as Video 1.

## Blackboard dropbox — paste these three lines

```
GitHub:  https://github.com/<your-username>/ist356-final-project
Video 1 (Overview & Demo, 2:xx):  <unlisted / view-only link>
Video 2 (Reflection, 6:xx):       <unlisted / view-only link>
```

## Final 60-second check

- [ ] `conda activate ist356 && python -m aircast run && python -m aircast verify`
      works from a fresh clone (or from a clean copy of this folder)
- [ ] `streamlit run app.py` opens with four tabs and no exception
- [ ] `python -m pytest` → 26 passed; `python -m ruff check .` → clean
- [ ] README includes the AI use statement
- [ ] Both video links open **without an access request** in a private window
- [ ] Video 1 < 3:00, Video 2 < 7:00, each covering every required item
      before the cut-off
- [ ] Video 2 shows your face throughout and sounds like you, not a script
