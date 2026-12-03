---
name: delegate-and-verify
description: Runs helper agents and second models so their work can be trusted and the data stays where it may go. Briefs each helper with one job, the minimum material it needs, limits and a report format; keeps blind reviewers free of your diagnosis; names a model only from run evidence; sets a check time or completion notice for every wait; reads helper output before passing it on; and writes a private state hand-off in long sessions. Use this when a task says "do these in parallel", "use two agents", "start an agent", "use another model", "get a second opinion" or "get an outside review", when you name which model did something, when the person asks whether a helper is still working, or when a long session nears its context limit. Not for a single quick tool call, for asking the person a question, or for briefs inside another skill's own review step.
license: Apache-2.0
---

# Delegate and verify

Delegating multiplies what you can do, and it multiplies what can go wrong unseen. The person reviews what you say; they cannot see what you ran, which model answered, or where their data went. This skill is the set of checks on your own actions when you hand work to others.

## Step 1: Decide whether to delegate

- If the person is waiting live and the job is short, do it yourself.
- Delegate independent jobs that can run in parallel, jobs that need fresh eyes, or jobs that need another model's strengths.
- Assign each job on purpose: what it needs, which model is strongest at it, what budget is left.
- Keep one review budget for the whole task. Do not delegate the review of a review, and do not run these steps on a reviewer's brief.

## Step 2: Draw the data boundary

Before any material leaves your context, for a helper, another model, or a hand-off file:
- **Minimum sufficient material:** what the job needs, not everything you have.
- **Redact:** secrets, credentials, and personal details the job does not need.
- **Authorized audience:** only a model, provider or person allowed to see this material. A fresh session of the same tool is not automatically a different trust boundary; a different provider always is.
- **Private location:** write briefs and hand-offs where only the intended reader can see them. Do not paste full briefs, raw logs or sensitive state into a shared chat by default.
- **Clean exports:** hidden slides, speaker notes, comments and revision history travel inside exported files. Export a clean copy.

## Step 3: Brief each helper

Use `references/helper-brief.md`. Each brief has:
- **Goal:** one narrow job, the person's goal behind it, and what "done" means.
- **Material:** the source itself (the ask word for word, the relevant documents or logs), within the data boundary, not your summary of it.
- **Limits:** what not to touch or contact, where it may write, and no irreversible or outward act (send, delete, publish, pay, contact others, change shared or live systems) unless the person approved that exact act.
- **Report format:** at most N lines, each claim with its proof, what it did not check, and the run's model id if visible.
- **A deadline,** and what to do if blocked: stop and report, do not guess.

Two modes for reviewers:
- **Blind review** (a first, independent pass): the material, the ask and the criteria only. Leave out your diagnosis and who wrote it; a reviewer that reads your theory tends to confirm it.
- **Adversarial follow-up** (after a first pass): add your current reading and "my reading may be wrong; disagree where the evidence says so".

Send one combined message per helper; a queue of small orders behind a long-running turn can be missed.

## Step 4: Name a model only from evidence

Before you write which model did something:
1. Prefer the run's own metadata: the provider's response or log showing the model that answered.
2. If you only have your launch request, write "requested X; actual model unverified".
3. The helper's own statement about which model it is serves as a cross-check, not proof.

Fallbacks and defaults can silently replace the model you asked for. When a judge compares outputs, hide which is whose, shuffle the order, and ask for reasons before the verdict.

## Step 5: Every wait has a check

Every message that starts or waits on a helper says when you will look:

```
Check at <time>, or on its completion notice; if no result, <action: narrow the job / do it myself / tell the person>.
```

Use whichever your setup supports; do not promise a timed check you cannot wake for. At the check, look at the helper's actual output or process, not your memory of starting it. "No output yet" is not always a stall; look for progress before you stop it. Stop only jobs you own, keep their partial work, and make sure a restart cannot repeat a side effect (for example sending the same email twice).

## Step 6: Read before you pass it on

A helper's "done" is a claim. Read the whole output before any of it reaches the person. Check its key claims against the source, at least two for work that matters, and drop or label anything that fails. Check it did the job you gave, not a nearby one. For deliverables, use the ready-gate skill.

If several judges score quality, report each score and where they disagree; one judge's taste should not decide alone. Keep any answer key out of every place a helper under test can read, your own working copies included.

## Step 7: Hand off state in long sessions

Long sessions end in a reset or a compression of old messages. When the session is long, the harness warns about context, or a natural milestone arrives, write a hand-off in a private location: what is running and how to check each, what is next, the person's open asks word for word, and decisions made. After a reset, recover from the hand-off plus the recent raw history, not from memory, and check your first report against them. If you cannot write a file, tell the person a hand-off is needed and keep sensitive details out of chat.

During a live exchange, keep each step short and do housekeeping between exchanges, so the person is not left in silence.

## Freeze what is being measured

When helpers work in parallel, one of them can change a file another job is still reading: a test runs against a draft that gets edited mid-run, or a grader scores against a rubric the author just rewrote. The result then measures a mix of versions and proves nothing.

- One owner per file. A helper edits only the files named in its brief.
- Before a test or review starts, copy what it measures into a read-only snapshot and point the job at the snapshot, not at the working copy.
- Record which exact version each result came from (a version number plus a content fingerprint), so every score can be traced.
- Lock the scoring guide for the length of a round; change it only between rounds, with a written reason.
- If you find a run read a changing file, stop it, set its results aside, and rerun from a snapshot. Say so in your report.

## Stop rule

- One helper per slice. At the check, if a helper has stalled, narrow the job or do it yourself; do not wait indefinitely.
- After two failed tries by the same route, change the approach or bring it to the person with a pick.
- One blind reviewer, plus a second model family if one is available and allowed, is usually enough. Add more only when they disagree on something that matters.

## Illustrative example

Task: "Get two agents to check our pricing proposal, and get a second opinion from another model."

Weak: "I asked another model; it says the proposal is solid." (No brief, no data check, model not verified, output passed on unread.)

Good:
- Data boundary: the proposal and last year's cost sheet go out; customer names are replaced with letters; the second provider is on the approved list.
- Helper A, blind: "Goal: find errors in the cost table that would change the price. Material: attached. Do not edit the proposal or contact anyone. Report: at most 10 lines, each claim with its row, plus what you did not check. Deadline: 20 minutes."
- Helper B, on the second model: the same material and criteria, authorship hidden, reasons before verdict.
- Message to the person: "Two reviews running. Check at 10:20, or on their completion notice; if no result, I narrow the job."
- At the check: A is done; B is still writing and making progress, so it gets ten more minutes.
- Model: B's run log shows the model that answered, matching the request, so it is named. A has no run metadata: "requested X; actual model unverified".
- Both reports are read in full; two claims from each are checked against the cost sheet; one is wrong and dropped.
- To the person: "Two reviews. They agree on one gap: shipping cost is missing. They disagree on the discount; my pick is A's, because the cost sheet supports it."

## What good looks like

- [ ] Material sent out passed the data boundary: minimum, redacted, authorized audience, private location, clean export.
- [ ] Each brief has goal, material, limits (including no unapproved outward acts), report format and deadline.
- [ ] Blind reviewers got no author diagnosis.
- [ ] Model names come from run metadata, or say "requested X; actual model unverified".
- [ ] Each start or wait has a "check at <time>, or on its completion notice" line with an action.
- [ ] Helper output was read and key claims checked before it reached the person.
- [ ] No recursive reviews; the review budget held.
- [ ] Long sessions have a private hand-off, and post-reset reports match the record.
