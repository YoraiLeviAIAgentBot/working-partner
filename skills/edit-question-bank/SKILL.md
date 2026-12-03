---
name: edit-question-bank
description: Adds, removes or overrides a question or a principle in the working-partner question bank, in the user's or the project's own bank file, without touching the plugin's default file. Use when the person says "add a question to the bank", "remove q04", "change that question", "stop asking me X", "add a principle", or wants the hook questions to sound different. Not for changing the hooks themselves or the picker model (that is config).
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
