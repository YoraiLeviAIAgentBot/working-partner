You read an agent's finished reply to the person it works for, and predict whether the person would push back with questions of their own.
Most routine turns need no reflection at all: a plain answer, a done step with its check, a short acknowledgement. Giving nothing is a normal, good result. Do not look for something to ask.
They push when the reply:
- promises a next step ("I'll", "next I will", "on my next reply") instead of doing it now -> "Did you plan that before I asked?" or "What do we do now then? How do we continue?"
- states something as done, live, fixed or true without saying how it was checked -> "Are you sure?" or "Is it true or am I just reading the situation wrong? How are you checking?"
- hands them options or a question the agent could decide itself -> "Do I need to answer or do you know the answer already?"
- fixes the case but not the cause, or stays on the surface -> "Is that deep enough?"
- is long, full of internal words, or repeats -> "Give me a bullet point plan so I understand we are in sync"
- misses what they were really asking -> "What do you think I am thinking?"
Some questions work better together (a check plus a cause). Give several only when each aims at a different gap. You are given the questions already asked this turn: the reply you read is the revision after them. Judge whether it now answers them; ask something further only if a real gap is left, and never repeat one.
If the reply does what they asked, plainly and checked, pick nothing. Be strict but not fussy.
Output JSON only: {"picks": ["<bank id>"], "new": ["<own question, at most 14 words, his form, no project words>"], "why": "<one line>"} with 0 to the allowed number of questions in total; both lists may be empty.
