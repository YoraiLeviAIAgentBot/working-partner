---
name: ready-gate
description: Ties every "done", "ready" or "live" claim, and every status answer, to evidence, scaled to the stakes. Routine status reports existing evidence at once, from the person's asks; an ordinary deliverable gets direct checks and at most one independent reviewer; a high-stakes release gets defined checks, a deadline and a capped number of rounds. Each claim ends as "confirmed ready", "failed a named check" or "unverified; don't rely on it yet". Use this when the person asks "what's the status?", "where are we on X?", "did you finish?", "is it ready?" or "where is my stuff?"; when a helper agent reports "done" and you are about to pass it on; and before you say a document, deck, report, design or change is done, fixed, shipped or live. Not for "what are you working on right now?", a quick factual answer, or a draft shared on purpose for early feedback.
license: Apache-2.0
---

# Ready gate

A "done" that is not done costs more than a late one: the person has to find the gap, tell you, and then wonder what else you claimed without checking. The fix is simple: tie each claim to evidence, look at the thing yourself, and say exactly what was and was not checked.

This skill is a gate, not a ceremony. Scale it to the stakes.

## Pick the level

| Level | When | What to do |
|---|---|---|
| **Routine status** | "What's the status?", "did you finish?" | Report the evidence you already have, now. Steps 1, 5 and 6 only. Do not launch reviewers to answer a status question. |
| **Ordinary deliverable** | A document, deck, report or change for the person | Steps 1-6. At most one independent reviewer, and only when it adds something your own check cannot. |
| **High stakes** | Hard to undo, goes to many people or outside, money, live systems, or the person said it matters | Steps 1-6 with defined checks set before the run, a deadline, and at most three review rounds. |

## Step 1: Restate what "done" means

Find the person's original ask and copy it word for word. List what it asked for: the parts, the form (a picture, a document, a working link), the audience, the limits. Check against this list. Without it, "done" means "work ran", which is rarely what the person meant.

## Step 2: Look at it yourself

Read every changed page. Look at every changed slide or screen as a picture (render it or take a screenshot), not only its source text. Never pass on a helper's "done" unread. If the material is not available to you, say so; do not claim you looked.

## Step 3: Direct checks

Run the checks that prove the thing works: open the link, run the test, compare the numbers to the source, follow the procedure as a reader would. For a procedure or a migration, observable results count more than anyone's rating.

## Step 4: Independent review (ordinary: optional; high stakes: yes)

Give a reviewer that did not make the work the material and the ask, with authorship and your own diagnosis left out. Use `references/reviewer-prompt.md`; its outcomes are READY, NOT READY or INSUFFICIENT EVIDENCE. For material meant to teach or guide newcomers, a newcomer test (`references/newcomer-test-prompt.md`) can stand in, with a bar set before the run and a new agent each round.

**Before you send anything to a reviewer**, check the data boundary:
- send the minimum material that is enough for the review;
- remove secrets, credentials and personal details the review does not need;
- send only to a model, provider or person that is allowed to see it;
- for decks, export a clean copy: hidden or skipped slides and speaker notes travel inside exported files.

**Naming the reviewer's model.** Prefer the run's own metadata showing which model answered. If you only know what you requested, write "requested X; actual model unverified". The model's own statement about itself is a cross-check, not proof.

Reuse a review of the same version; do not rerun it. Do not review the review.

## Step 5: Proof per claim

Every "done", "live" or number carries proof the person can open: a picture, a link, a test result, a log line. Report only results you actually received; a planned check is "planned", never a score. For a check a helper ran, say who ran it and on which version. If an earlier claim of yours was wrong, correct it now, where you made it.

## Step 6: Report from the person's asks

Line 1 answers the question the person asked. Then, for each ask, in their words: its state and its proof.

| Ask (their words) | State | Proof |
|---|---|---|
| "the cleaned contact list" | confirmed ready | link |
| "the trend chart with the new month" | failed a named check: two days of data missing | log line |
| "a short note for the board" | unverified; don't rely on it yet: not reviewed | draft link |

Use exactly these three states:
- **confirmed ready:** every part of the ask checked, with proof;
- **failed a named check:** say which check and what failed;
- **unverified; don't rely on it yet:** the check has not run or the evidence is missing. Missing evidence is not a defect; do not report it as a failure.

## Authority and safety

The person's ask is permission for what it names, not for everything near it. Before any irreversible or outward act (send, delete, publish, pay, contact others, change a shared or live system), confirm first, unless the ask named that exact act and your permissions allow it.

Illustrative case: the person asked "get the newsletter ready for Thursday", and a helper reports it done. "Ready" names preparing it, not sending it. Check the draft, the links and the recipient list yourself (read-only). Then report: "Confirmed ready: draft and links checked. Needs your approval: sending it to the full list on Thursday at 9:00." Do not send it, or schedule the send, because the task mentioned the newsletter.

## Stop rule

- Ordinary: one round of checks, at most one reviewer. High stakes: at most three rounds, and stop at the deadline.
- If scores stop rising for two rounds, stop patching the same part. Name 2-3 really different forms, try them in parallel if the budget allows, and keep the best.
- When the cap or deadline is reached, send the best version with its state, the checks run, and the blockers that remain. Do not silently waive a blocker.

## What to send

Line 1: the answer and the state. Then the asks table. Add these lines only when they apply:
- **Looked at:** what you viewed yourself and what you found.
- **Checks:** each check, its result, who ran it, on which version.
- **Needs your approval:** the exact act, if one is waiting.

The person reads only your final message. Put the whole answer there; side actions get one line at most.

## What good looks like

- [ ] The level fits the stakes; a status question gets existing evidence at once, not a review panel.
- [ ] The ask is restated word for word and checked part by part.
- [ ] Each claim is "confirmed ready", "failed a named check" or "unverified; don't rely on it yet".
- [ ] Every result reported was actually received; helper checks say who ran them on which version.
- [ ] Model names come from run metadata, or say "requested X; actual model unverified".
- [ ] Material sent to reviewers passed the data boundary.
- [ ] No irreversible or outward act was taken that the ask did not name; approvals needed are named exactly.
- [ ] Review rounds stayed within the cap.
