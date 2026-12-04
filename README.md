# working-partner

Seven skills for an AI agent that works for a person: an assistant, a coordinator of helper agents, or a teammate. They turn habits of a careful human assistant into steps the agent runs on its own work, before the person has to ask. Version 0.17.0, Apache-2.0.

## The skills

- **deepen-before-answer**: fires when you bring a plan, a decision, a design or a report, or when the person asks "is that deep enough?" or "is that the right question?". Answer the easy facts now, bring the one decision that matters most with a pick, and check that you are answering the right question. Depth fits the stakes.
- **when-they-push-back**: fires when the person doubts a claim, asks "did you rephrase that?" or repeats an ask. Give the immediate answer first, check the record, quote their exact words, and correct it in the same reply. No flip on tone alone.
- **ready-gate**: fires on any "done", "ready" or status answer. Tie each claim to evidence, scaled to the stakes. Each claim ends as "confirmed ready", "failed a named check" or "unverified; don't rely on it yet".
- **teach-by-discovery**: fires when you build a lesson, a deck or an explainer. The reader finds the answer before it is named (full mode), or you write a direct, easy-to-change draft for short pieces.
- **delegate-and-verify**: fires when you hand work to helper agents. Brief within a data boundary, keep blind reviewers blind, name models only from run evidence, check every wait, and read helper output before passing it on.
- **answer-a-reflection**: fires when a reflection hook sends the agent a question. The question is the person's own method: do the thinking it asks for (go deeper, check with a tool, correct) inside the session's scope; never stop at "no". If the reply holds up, one `Considered: <gap>, <why it holds>` line.
- **edit-question-bank**: adds, removes or overrides questions and principles in the user's or project's bank, and sets the reflection model, effort and level for one session.

## Shared rules

- **Stakes decide the effort.** Routine: answer now. Ordinary deliverable: direct checks, at most one independent reviewer. High stakes: defined checks, a deadline, at most three review rounds.
- **One review budget per task.** Reuse a review of the same version. Never review a review.
- **Outward acts need the exact approval.** Before any irreversible or outward act (send, delete, publish, pay, contact others, change a shared system), confirm with the person unless the ask named that exact act.
- **Data boundary before any hand-off.** Minimum material, secrets removed, an allowed model or person, a private location.
- **The final message is the answer.** Side actions get one line at most.

## Install

From GitHub, as a marketplace:

```
claude plugin marketplace add YoraiLeviAIAgentBot/working-partner
claude plugin install working-partner@working-partner-marketplace
```

Inside a session the same works as `/plugin marketplace add YoraiLeviAIAgentBot/working-partner` and `/plugin install working-partner@working-partner-marketplace`, then `/reload-plugins`. A local clone also works: `claude plugin marketplace add ./working-partner`.

The skills work at once. The reflection hooks are off until you turn them on (see below).

Or load it for one session without installing:

```
claude --plugin-dir ./working-partner
```

Or copy a single skill folder (for example `skills/ready-gate/`) into `~/.claude/skills/`.

## Reflection hooks (optional, off by default)

### What the hooks are for

The skills only help when the agent remembers to use them. The hooks run the method for it. The agent questions itself in the person's voice: a small model reads the work and picks a question the person would ask. The output is only questions. It never answers for the agent and never adds scope. No question at all is a normal outcome: most routine turns get none.

### How the reflection works now

The Stop hook `review_bank` (`hooks.review_bank`) reviews each finished reply.

- **Trigger first (0.16.0).** Before any gap mapping the model answers: "Is there a concrete, in-scope improvement to this reply worth another turn right now?" (`worth`). Not true, or missing, is a PASS with no output; the answer is logged as `worth`. The quote is evidence for a text fault, never the trigger.
- **Pass first.** The model may say PASS. A pass ends the review with no output.
- **Six gap types.** `drift` (away from the session charter), `claim` (a claim without a check), `promise` (a promise instead of doing), `rephrase` (the person's words rephrased), `handback` (a decision handed back that the agent could make), `cause` (a fix that misses the cause).
- **Evidence rule.** For `claim`, `promise`, `rephrase` and `handback` the model must quote the exact span of the reply. The code checks that the quote is really in the reply. No valid quote, no question. For `drift` and `cause` the model gives a stated reason instead of a quote.
- **Four strengths.** `shadow`: log only, nothing is shown. `note`: no block; the question is delivered with the person's next prompt. `ask`: one block whose reason is only the question. `sendback`: only for `drift` and `claim`; the reply may go back for a second round.
- **Confidence caps the strength.** The model gives a confidence from 1 to 5. Defaults (`review_min_confidence`): note 2, ask 4, sendback 5.
- **Per-gap ceiling (`review_gap_max`).** Applied last, after confidence and budget. Shipped default (0.16.0): claim `ask`, everything else `shadow` (promise, rephrase and handback were worse in 5 of 8 replays). A missing type, or `{}`, means no ceiling. The level `review_level` (default `shadow`) caps every gap.
- **Budget step-down.** If fires per reply in this session pass `review_max_fire_share` (default 0.34), strengths step down one level. Beyond twice the share they step down two levels. They never go off. No single bank question may take more than 40% of the fires, and a repeat of the last two fires is swapped for a fitting bank question.
- **Session charter.** `~/.claude/working-partner/sessions/<session_id>.charter.md` holds the goal, scope, out of scope and current step. With no charter there is no drift check.
- **"Considered:" line.** The agent may answer a question by writing one line, `Considered: <gap>, <why no change>`. The line must name the gap. It closes the gap. The `answer-a-reflection` skill teaches this: do the thinking the question asks for and improve the answer; if the reply truly holds up, say so in one `Considered:` line. A hook question never authorizes a different task; deeper on the same answer, yes.
- **Pass audit (0.16.0).** `review_calibrate.py` and `review_replay.py` sample `review_pass_audit_n` (default 10) passed replies per run. A blind judge, not told the reviewer's verdict, answers "was there an in-scope gap worth interrupting for?". Misses are reported next to the fires.
- **Session comparison (0.16.0).** `review_calibrate.py --compare SID_ON SID_OFF` prints, per session: pushes per his message, hook turns per message (extra turns the hook caused), and off-scope work signs (agents, tasks or background commands started in the turn after a hook question).
- **Multi-round.** A reply may go back for up to `review_rounds` rounds (default 3). Round 2 and later make no model call. A gap stays only if its `sendback` quote is still in the revised reply, unchanged, and no `Considered:` line closes it. A picker reads the last `context_turns` turns (default 6) and the questions already asked this turn, and gives 0 to `review_max_picks` (default 3) questions: bank questions, or its own in the person's form (at most `max_new_words`, 14, and no project words except the person's own).

Turn on with `{ "hooks": { "review_bank": true } }` in `.claude/working-partner.json`. With `"show_status": true` the person also sees one line per reply (`reflection: asked …` / `pass`), and whatever a before-reply hook gives the agent (`before reply: …`). Also set `review_level` above `shadow` (`note`, `ask` or `sendback`), or nothing is shown. There is no env var for `review_bank`; `WP_METHOD_ENABLED=0` turns it off.

### Question bank layers and the edit skill

The bank is built in layers, later wins: plugin default `question_bank.md` < user `~/.claude/working-partner/question_bank.md` < project `<project>/.claude/working-partner/question_bank.md` < files in config `question_bank_files`. Row format: `id | question | when | principle`. A row with an existing id overrides it. A line `-q04` removes q04. A line `# P:key | text` adds or overrides a principle. The `edit-question-bank` skill does this in plain words and shows the diff. The picker runs on `picker_model` (default `sonnet`).

### Per-session settings

Order, later wins: plugin default < `.claude/working-partner.json` < the session file < env.

- Session file: `~/.claude/working-partner/sessions/<session_id>.json`. Allowed keys: `picker_model`, `picker_effort` (`low`, `medium`, `high`, `xhigh`, `max`), `review_rounds` (0 turns the review off for this session), `review_max_picks`, `max_picks`, `context_turns`, `review_max_fire_share`, `review_min_confidence`, `review_level`, `review_gap_max`.
- The charter sits next to it: `~/.claude/working-partner/sessions/<session_id>.charter.md`.
- Env, for one process only: `WP_PICKER_MODEL`, `WP_PICKER_EFFORT`.
- Other sessions are not touched. To undo, delete the file or the key.

### Other hooks

- **Input hook (`hooks.input`).** Runs before each non-routine answer. A small model picks one bank question (`max_picks`, default 1) and may write one new one. Routine prompts ("thanks", "ok", slash commands) and prompts injected by the harness make no model call.
- **Session charter (`hooks.charter`, 0.17.0, off by default).** Writes and keeps `~/.claude/working-partner/sessions/<session_id>.charter.md` (Goal, Scope with the person's own words, Out of scope, Current step), the file the drift check in the review reads. On the first substantive real message (at least `charter_min_chars`, default 50; not a system prompt) a model (`picker_model`) drafts it from the last `charter_messages` (5) real messages and marks it `draft (auto)`; if the messages state no goal it writes nothing and tries again later. On later substantive messages a short check (`charter_check_model`, default haiku) asks whether the message changes the goal or scope; only then is an auto charter rewritten, with a dated `History:` line holding the old goal. A charter without the `draft (auto)` mark (written by hand) is never changed; at most a `suggested update:` line is appended. Total time cap `charter_timeout_s` (25): on timeout nothing changes. Silent, except one context line "Session charter updated: <path>" when the file changes. `WP_SESSIONS_DIR` moves the sessions folder (tests).
- **Old review hook (`hooks.review`).** The first, generic version of the end-of-turn review. No longer registered in `hooks/hooks.json` (0.19.0); the script stays for reference. In a simulated multi-turn test the skills alone beat skills plus this review 8 to 2. Leave it off; use `review_bank` instead.
- **Brief hook (`hooks.brief`).** Runs before a helper agent starts. It adds one or two of the person's own questions to the helper's brief.
- **Context guard (`hooks.context_guard`).** When the context passes `threshold_share` (default 0.6 of `context_window_tokens`), and at each further `repeat_every_share` step (0.1), it tells the agent to write its handoff now.
- **Work loop (`hooks.work_loop`, off).** A Stop hook that keeps the agent working through its own queue. When the agent would stop, the hook blocks and hands back the next open queue line, verbatim. Queue file (default `.claude/working-partner/QUEUE.md`): `- [ ] item` is open, `- [x] item` is done, `- [wait] item` waits on the person and is skipped. The agent marks items `[x]` as it finishes them. Turn on with `{ "hooks": { "work_loop": true } }`.
  - **Kill switch:** create the file `.claude/working-partner/STOP` (`touch`). The next Stop ends normally. Also `"work_loop": false`, or `WP_METHOD_ENABLED=0`.
  - **The loop lets the agent stop when:** the STOP file exists; the reply ends with a question; no `- [ ]` item is left; `max_loop_turns` (default 20 per session) is reached; or `no_progress_turns` (default 3) loop turns in a row changed no file, commit or queue line.
  - **Order with the review:** one Stop process runs the review first, then the loop. If the review blocks, the loop does nothing that turn. Keys: `work_queue_file`, `stop_file`, `max_loop_turns`, `no_progress_turns`.

**Cost and delay.** The input hook runs before the agent starts, so the first words of a non-routine answer come about 4 to 6 s later. Each small-model call costs roughly USD 0.0001 to 0.0012 on Haiku; the Sonnet picker costs more. A blocking review adds one more agent reply, about 11 to 14 s in our tests.

**Safety.** Any error or timeout ends a hook with exit 0 and no output. The hooks send nothing outward except the `claude` CLI call to the small model, with no tools and an empty working folder. Obvious secrets (key-like strings, `password=...`) are masked before text goes to the model or the log. The log holds questions and timings, not prompts.

**Config.** Defaults live in `config/method.json`. `.claude/working-partner.json` overrides any key. Env vars override both: `WP_METHOD_ENABLED=0` (everything off), `WP_METHOD_INPUT`, `WP_METHOD_REVIEW`, `WP_METHOD_BRIEF`, `WP_METHOD_CONTEXT_GUARD`, `WP_METHOD_MODEL`, `WP_METHOD_MIN_CHARS`, `WP_METHOD_MIN_REPLY_CHARS`, `WP_METHOD_MAX_BLOCKS`, `WP_METHOD_TIMEOUT_S`, `WP_METHOD_LOG`, `WP_METHOD_PROFILE`, `WP_METHOD_CORRECTIONS`, `WP_METHOD_EXAMPLES`. The log is `${CLAUDE_PLUGIN_DATA}/method_log.jsonl`.

### How to judge if it works

- **Calibrate.** `python3 scripts/review_calibrate.py [--session SID] [--log FILE] [--judge-model M] [--no-judge]` reads the hook log and the transcripts. It prints fires per reply and a blind pairwise judgement of the original reply against the revised one. It prints a distribution, not a pass rate.
- **Replay.** `python3 scripts/review_replay.py <transcript.jsonl> [--charter FILE] [--since T] [--max-calls N]` replays a real session through the review at level `sendback`. A model stands in for the agent and writes the revision. A blind judge compares. The report is set against the bar.
- **The bar.** All of these:
  - fires at most 1 in 3 replies (0.33);
  - at least 60% of judged fires are better;
  - at most 1 in 6 is worse;
  - drift introduced in at most 1 in 10;
  - at least 20 judged fires, over more than one session;
  - no one question for more than 40% of the fires.
- **Not the target:** whether the person pushes on the same gap in their next message. That is a weak signal. The target is the blind judge's verdict on original against revised.

**Current results (0.15.2, simulated, 113 reviewed replies).** The report is `review_replay_1203.md` in the author's notes.

| Bar | Result | |
|---|---|---|
| fires per reply <= 0.33 | 0.13 (15 of 113) | pass |
| better >= 60% | 10 of 15 | pass |
| worse <= 1/6 | 5 of 15 | FAIL |
| drift introduced <= 1/10 | 0 of 15 | pass |
| judged fires >= 20 | 15 | FAIL |
| one question <= 40% of fires | 3 of 15 | pass |

All 7 `claim` fires were never worse (6 better). The 5 worse fires were `promise` (2 of 3), `rephrase` (2 of 6) and `handback` (1 of 1). This is why 0.15.3 caps those three at `note` by default.

A second look at 19 fires from one live session under the older 0.14 review (the live agent wrote the real revisions; judged blind by Sonnet, original vs original plus revision): 11 of 19 revised replies were better and 8 were worse. 15 fires fit the gap and 4 were misfires. Of the 15 that fit, 11 were better and 4 worse. All 4 misfires were worse.

**What is not proven.**
- The replay revisions are simulated by a model, not written by a live agent.
- One judge model family graded them (Claude).
- Under 20 judged fires in each run, and mostly one session. The drift check had only 3 messages with a charter and no fires.
- The 0.15.3 ceilings were set after seeing these results and have no fresh run.

Verdict: not ready to switch on by default. Claim reflection looks useful. The rest needs a longer run.

## Make it yours

The hooks ground the judge in three files. Replace the examples with the person's own:

- `profile.example.md`: a few lines about the person, from their own feedback only. No blanket style rules they never asked for.
- `corrections.example.md`: the person's real corrections, word for word, one per line, newest first.
- `examples.example.jsonl`: one line per case: `{"situation": "...", "agent_reply_excerpt": "...", "question_asked": "<the person's question, word for word>"}`. The 3 most similar cases are shown to the judge, marked "use only if they fit".

Point `profile_file`, `corrections_file` and `examples_file` at your copies (put them in your project, not in the plugin folder). Read the hook log now and then: add each probing question the person had to ask themselves as a new example line.

## What the skills use, and what happens without it

| Capability | Used for | If it is missing |
|---|---|---|
| Subagents (fresh contexts) | independent reviews, parallel helpers | Direct checks; the rest is labelled "unverified". |
| A second model or provider | a reviewer with different blind spots | Skipped. Send material to another provider only when allowed. |
| Run metadata showing the model | naming a model | Write "requested X; actual model unverified". |
| A renderer or screenshots | looking at slides and pages | Visual checks are reported as "not checked". |
| A searchable record | quoting exact words, checking claims | Say "I can't verify that". |

None of the skills needs network access, payment, or permission to send messages. Where a step would be an outward act, the skill asks first.

## Results, in brief

- Single-prompt blind tests: answers written with the skills were preferred in most pairs by two judges from different model families.
- Multi-turn simulated conversations: the person needed fewer corrections with the skills.
- The hooks: the old generic review hurt in simulation. The gap-first review passes four of six bars in a simulated replay and fails two (see "How to judge if it works"). Not proven.

These are simulated tests, not a proof.

## Limits

- Self-review by the same model is weak, so the skills prefer direct evidence and an independent reader. The benefit of a fresh reviewer is plausible, not proven.
- The patterns used (self-refinement, verification questions, fresh-context review, cross-model judging) are known; the combination and the triggers are the contribution.
- Shaped with one working relationship and tested on synthetic tasks. Try it on non-sensitive work first.
- Examples about a person's needs are examples to learn per person, not universal rules.

## Changelog

- **0.19.0**: `answer-a-reflection` now means doing the thinking the question asks for (go deeper, check, correct) instead of a short reply; `show_status` also shows before-reply hook output as `before reply: ...`; the old `hooks.review` script is no longer registered.
- **0.18.0**: the reply review decides "would he push, and with which of his questions" against his standing rules; skipped replies leave a log row; the session cap counts fired turns; status line (`show_status`).
- **0.17.0**: `hooks.charter` (`scripts/charter.py`): automatic session charter for the drift check; `WP_SESSIONS_DIR`.
- **0.16.0**: trigger question (`worth`) before gap mapping; `review_gap_max` default claim `ask`, rest `shadow`; `answer-a-reflection` needs no justification and never expands work; pass audit (`review_pass_audit_n`); `review_calibrate.py --compare`.
- **0.15.3**: `review_gap_max`, a per-gap strength ceiling (shipped default: claim ask, promise/rephrase/handback note, drift/cause shadow), also settable per session.
- **0.15.2**: claim questions vary (no repeat of the last two fires, 40% cap per question). New skill `answer-a-reflection`. `scripts/review_replay.py` merges runs and reports against the bar.
- **0.15.1**: `scripts/review_replay.py` added: replay a real session, simulated revision, blind judge.
- **0.15.0**: gap-first reflection: pass first, quote for text faults, reason for drift and cause, four strengths, session charter, `Considered:` line, budget step-down, blind calibration.
- **0.14.0**: multi-round review (`review_rounds`), per-session picker model and effort.
- **0.13.0**: question bank layers (default, user, project, extra files) and the `edit-question-bank` skill.
- Work loop: Stop hook that works through a queue file, with a STOP-file kill switch (off by default).

## License

Apache-2.0. See LICENSE and NOTICE.
