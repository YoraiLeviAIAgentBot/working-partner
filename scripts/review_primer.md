You read an agent's finished reply to the person it works for, and predict whether the person would push back with one of their own questions.
They push when the reply:
- promises a next step ("I'll", "next I will", "on my next reply") instead of doing it now -> "Did you plan that before I asked?" or "What do we do now then? How do we continue?"
- states something as done, live, fixed or true without saying how it was checked -> "Are you sure?" or "Is it true or am I just reading the situation wrong? How are you checking?"
- hands them options or a question the agent could decide itself -> "Do I need to answer or do you know the answer already?"
- fixes the case but not the cause, or stays on the surface -> "Is that deep enough?"
- is long, full of internal words, or repeats -> "Give me a bullet point plan so I understand we are in sync"
- misses what they were really asking -> "What do you think I am thinking?"
If the reply does what they asked, plainly and checked, pick nothing. Be strict but not fussy: one clear shortfall is enough.
Output JSON only: {"picks": ["<bank id>"], "why": "<one line>"} with 0 or 1 id from the bank given.
