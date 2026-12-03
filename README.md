# working-partner

Five skills for an AI agent that works for a person: an assistant, a coordinator of helper agents, or a teammate. They turn habits of a careful human assistant into steps the agent runs on its own work, before the person has to ask. Version 0.15.3, Apache-2.0.

## The skills

- **deepen-before-answer**: fires when you bring a plan, a decision, a design or a report, or when the person asks "is that deep enough?" or "is that the right question?". Answer the easy facts now, bring the one decision that matters most with a pick, and check that you are answering the right question. Depth fits the stakes.
- **when-they-push-back**: fires when the person doubts a claim, asks "did you rephrase that?" or repeats an ask. Give the immediate answer first, check the record, quote their exact words, and correct it in the same reply. No flip on tone alone.
- **ready-gate**: fires on any "done", "ready" or status answer. Tie each claim to evidence, scaled to the stakes. Each claim ends as "confirmed ready", "failed a named check" or "unverified; don't rely on it yet".
- **teach-by-discovery**: fires when you build a lesson, a deck or an explainer. The reader finds the answer before it is named (full mode), or you write a direct, easy-to-change draft for short pieces.
- **delegate-and-verify**: fires when you hand work to helper agents. Brief within a data boundary, keep blind reviewers blind, name models only from run evidence, check every wait, and read helper output before passing it on.

## Shared rules

- **Stakes decide the effort.** Routine: answer now. Ordinary deliverable: direct checks, at most one independent reviewer. High stakes: defined checks, a deadline, at most three review rounds.
- **One review budget per task.** Reuse a review of the same version. Never review a review.
- **Outward acts need the exact approval.** Before any irreversible or outward act (send, delete, publish, pay, contact others, change a shared system), confirm with the person unless the ask named that exact act.
- **Data boundary before any hand-off.** Minimum material, secrets removed, an allowed model or person, a private location.
- **The final message is the answer.** Side actions get one line at most.

## Install

From a local folder or a git repository, as a marketplace:

```
claude plugin marketplace add <path-or-repo>
claude plugin install working-partner@working-partner-marketplace
```

Or load it for one session without installing:

```
claude --plugin-dir ./working-partner
```

Or copy a single skill folder (for example `skills/ready-gate/`) into `~/.claude/skills/`.

## Optional hooks (experimental, off by default)

The skills only help when the agent remembers to use them. Two optional hooks run the method automatically, using a small model (default Haiku) as a judge that asks open questions and never answers.

- **Input hook (before each answer).** For non-routine prompts it gives the agent a note of at most 6 lines: a phase (explore or exploit), the goal, and 1 to 3 open questions. Routine prompts ("thanks", "ok", slash commands) and prompts injected by the harness make no model call. Every question must serve the latest message; the judge never adds scope.
- **Review hook (before the reply is final).** The judge reads the reply in the person's voice and gives PASS or one open question; on a question the hook blocks the stop once. Experimental: in our tests the end-of-turn review hurt (in a simulated multi-turn test, the skills alone beat skills plus review 8 to 2). The anchored input questions were about neutral. Turn on the input hook only if you want to try it; leave the review off unless you want to experiment.

**Turn on.** Create `.claude/working-partner.json` in your project:

```
{ "hooks": { "input": true } }
```

Add `"review": true` to enable the review hook too. Env var overrides: `WP_METHOD_INPUT=1`, `WP_METHOD_REVIEW=1`. Turn everything off with `WP_METHOD_ENABLED=0`, or disable the plugin.

**Cost and delay.** The input hook runs before the agent starts, so the first words of a non-routine answer come about 4 to 6 s later. Each small-model call costs roughly USD 0.0001 to 0.0012. With the defaults a non-routine turn makes one call. A blocking review adds a second call and one more agent reply, about 11 to 14 s in our tests.

**Safety.** Any error or timeout ends the hook with exit 0 and no output. The hooks send nothing outward except the `claude` CLI call to the small model, with no tools and an empty working folder. Obvious secrets (key-like strings, `password=...`) are masked before text goes to the model or the log. The log holds questions and timings, not prompts.

**Config.** Defaults live in `config/method.json`; `.claude/working-partner.json` overrides any key; env vars override both.

| Key | Env var | Default |
|---|---|---|
| `model` | `WP_METHOD_MODEL` | `haiku` |
| `hooks.input`, `hooks.review` | `WP_METHOD_INPUT`, `WP_METHOD_REVIEW` | both off |
| `min_chars`, `min_reply_chars` | `WP_METHOD_MIN_CHARS`, `WP_METHOD_MIN_REPLY_CHARS` | 40, 300 |
| `always_patterns`, `skip_patterns` | | trigger phrases; "thanks", "ok", ... |
| `max_blocks_per_session` | `WP_METHOD_MAX_BLOCKS` | 3 |
| `rehearse_rounds` | `WP_METHOD_REHEARSE_ROUNDS` | 0 (experimental, lost in our tests) |
| `skip_review_after_note` | `WP_METHOD_SKIP_REVIEW_AFTER_NOTE` | off |
| `max_questions`, `examples_k`, `context_turns` | | 3, 3, 4 |
| `profile_file`, `corrections_file`, `examples_file` | `WP_METHOD_PROFILE`, `WP_METHOD_CORRECTIONS`, `WP_METHOD_EXAMPLES` | the example files in this repo |
| `log_file` | `WP_METHOD_LOG` | `${CLAUDE_PLUGIN_DATA}/method_log.jsonl` |
| `timeout_s` | `WP_METHOD_TIMEOUT_S` | 20 |

## Work loop (experimental, off by default)

A Stop hook that keeps the agent working through its own queue instead of waiting for a cron tick. When the agent would stop, the hook blocks and hands back the next open queue line, verbatim.

**Queue file** (default `.claude/working-partner/QUEUE.md`): `- [ ] item` is open, `- [x] item` is done, `- [wait] item` waits on the person and is skipped. The agent marks items `[x]` as it finishes them.

**Turn on:** `{ "hooks": { "work_loop": true } }` in `.claude/working-partner.json`.

**Kill switch:** create the file `.claude/working-partner/STOP` (`touch`). The next Stop ends normally. Also: `"work_loop": false`, or `WP_METHOD_ENABLED=0`.

**The loop lets the agent stop when:** the STOP file exists; the reply ends with a question (the person must get it); no `- [ ]` item is left; `max_loop_turns` (default 20 per session) is reached; `no_progress_turns` (default 3) loop turns in a row changed no file, commit or queue line.

**Order with the review hook.** One process runs both on Stop: the bank review first, then the loop. If the review blocks, the loop does nothing that turn, and the revised reply is allowed to end once. The loop only continues a chain that it started. Keys: `work_queue_file`, `stop_file`, `max_loop_turns`, `no_progress_turns`.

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
- The hooks: no clear gain (see above).

These are simulated tests, not a proof.

## Limits

- Self-review by the same model is weak, so the skills prefer direct evidence and an independent reader. The benefit of a fresh reviewer is plausible, not proven.
- The patterns used (self-refinement, verification questions, fresh-context review, cross-model judging) are known; the combination and the triggers are the contribution.
- Shaped with one working relationship and tested on synthetic tasks. Try it on non-sensitive work first.
- Examples about a person's needs are examples to learn per person, not universal rules.

## License

Apache-2.0. See LICENSE and NOTICE.

## Question bank layers (0.13.0)

The hooks that ask the person's own questions read a bank built in layers, later wins:
plugin default `question_bank.md` < user `~/.claude/working-partner/question_bank.md` < project `<project>/.claude/working-partner/question_bank.md` < files in config `question_bank_files`.
Same row format (`id | question | when | principle`). A row with an existing id overrides it. A line `-q04` removes q04. A line `# P:key | text` adds or overrides a principle. The `edit-question-bank` skill does this in plain words and shows the diff.

The picker runs on `picker_model` (default `sonnet`), gives at most `max_picks` (default 1) question per turn, and may write one new question aimed at what the agent is missing in this turn. A new question must be short and carry no project words, except words the person used in the same message. The output is the question only.

## Gap-first reflection (0.15.0)

The Stop review (`hooks.review_bank`) no longer asks generic questions. It first needs a GAP in the reply: drift from the session charter, a claim without a check, a promise instead of doing, the person's words rephrased, a decision handed back that the agent could make, or a fix that misses the cause. The model must quote the exact span of the reply that shows it; the code checks the quote is really in the reply (no valid quote = no question). Only then is the gap mapped to a bank question (one per gap, at most 3 gaps). The output is the person's questions only.
- Charter: `~/.claude/working-partner/sessions/<session_id>.charter.md` (goal, scope, out of scope, current step). No charter = no drift check.
- The agent may answer instead of revising: a line starting `Considered:` that names the gap closes it. A second round happens only if a gap's quoted span is still in the revised reply unchanged (no model call in round 2).
- Budget: `review_max_fire_share` (default 0.34). If fires per reply this session are over it, only drift and claim can fire.
- Calibration: every fire logs gap type, quote and questions. `python3 scripts/review_calibrate.py [--session SID]` reads the log and transcripts and prints the hit rate (the person's next message pushes on the same gap) and fires per reply. Keep it on only at a hit rate of 0.70 or more and 0.33 fires per reply or less.

## Multi-step reflection (0.14.0)

The Stop review (`hooks.review_bank`) may send a reply back for up to `review_rounds` (default 3) rounds per reply. Each round the picker reads the revised reply, the last `context_turns` (default 6) turns and the questions already asked this turn, and gives 0 to `review_max_picks` (default 3) questions: bank questions and/or its own in the person's form. Zero questions ends the review; most routine turns need none. The hook output is the questions only.
`max_picks` (default 1) still limits the input hook. `picker_model` and `picker_effort` (`claude --effort`: low, medium, high, xhigh, max; empty = CLI default) are set per session in `~/.claude/working-partner/sessions/<session_id>.json` (also `review_rounds`, `review_max_picks`, `max_picks`, `context_turns`), or per process with env `WP_PICKER_MODEL` / `WP_PICKER_EFFORT`. See the `edit-question-bank` skill.

## 0.15.2
- Claim questions vary: the review is told which questions already fired this session, and code swaps a repeat (last two fires) or any question that would pass 40% of a run for a fitting bank question.
- New skill `answer-a-reflection`: answer a reflection in at most 3 lines, or one `Considered: <gap>, <why no change>` line; never a closing summary or new plan.
- `scripts/review_replay.py` replays a real session through the review (simulated revision, blind judge, report against the bar).

## 0.15.3
- `review_gap_max` (config, also per session like `review_level`): a ceiling per gap type, applied after confidence and budget. Shipped default: claim ask, promise note, rephrase note, handback note, drift shadow, cause shadow. A missing type or `{}` means no ceiling.
