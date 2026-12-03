---
name: edit-question-bank
description: Adds, removes or overrides a question or a principle in the working-partner question bank, in the user's or the project's own bank file, without touching the plugin's default file. Use when the person says "add a question to the bank", "remove q04", "change that question", "stop asking me X", "add a principle", or wants the hook questions to sound different. Also sets the picker model, thinking effort, review rounds or number of questions for THIS session only ("use opus for the reflections here", "more effort", "no reflections for now"). Not for changing the hooks themselves.
license: Apache-2.0
---

# Edit the question bank

The bank is built in layers, later wins:

1. plugin default `question_bank.md` (never edit it)
2. user bank `~/.claude/working-partner/question_bank.md` (all projects)
3. project bank `<project>/.claude/working-partner/question_bank.md` (this project only)
4. extra files listed in config `question_bank_files`

Ask one thing only if unclear: user bank (every project) or project bank (this one). Default: user bank.

## Row formats (one per line)

- Add: `q40 | Question text? | when to ask it | think`
  Use a new id (q40 and up). Principle is one of the `# P:` keys.
- Override: same format with an EXISTING id. The new row replaces the old one.
- Remove: `-q04` on its own line.
- Principle: `# P:key | text` adds a principle or replaces the text of one.

## Steps

1. Read the bank as the hooks see it: the default file, then the user file and the project file if they exist.
2. Find the id to override or remove. For a new question, pick an unused id and a principle.
3. Write the line to the chosen file (create the folder and file if missing). Keep the person's words exact; do not rephrase their question.
4. Show the diff: the lines you added, replaced or removed, and the effective row after layering.
5. Say that the change applies from the next message.

## Picker model and effort for this session only

Settings resolve in this order, later wins: plugin default < user/project config (`.claude/working-partner.json`) < the session file `~/.claude/working-partner/sessions/<session_id>.json` < env `WP_PICKER_MODEL` / `WP_PICKER_EFFORT` (that process only).
A session file touches only its own session id; other sessions and the machine config stay as they are.

1. Get this session's id (the hook input `session_id`; the transcript file name under `~/.claude/projects/<project>/` is the same id).
2. Write `~/.claude/working-partner/sessions/<session_id>.json`, merging into any existing file. Allowed keys: `picker_model` (alias like `sonnet`, `opus`, `haiku`, or a full model name), `picker_effort` (`low`, `medium`, `high`, `xhigh`, `max`; passed as `claude --effort`), `review_rounds` (0 turns the Stop review off for this session), `review_max_picks`, `max_picks`, `context_turns`.
   Example: `{"picker_model": "opus", "picker_effort": "high", "review_rounds": 4}`
3. Show the file. Say it applies from the next reply, and that other sessions are not affected. To undo, delete the file or the key.
