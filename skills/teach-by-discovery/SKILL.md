---
name: teach-by-discovery
description: Builds teaching material so the reader finds the answer before it is named. Two modes - a full discovery story (storyboard first, a real case, the obvious fixes shown failing, then the answer) for deliberate teaching, and a direct, easy-to-change draft for short explainers and edits. Defines every term at first use, keeps diagrams true and editable, and links evidence in place. Use this when you write or restructure a lesson, training deck, workshop, onboarding guide, explainer or chapter that others should learn from, or when the person says "make them come up with it themselves", "outline it like a book" or "explain it from scratch". Not for status reports, one-off answers, API reference, code comments, or urgent runbooks (those lead with the steps).
license: Apache-2.0
---

# Teach by discovery

The strongest teaching material lets the reader find the answer themselves. It shows a real problem, lets them watch the obvious fixes fail, and names the answer only when they could almost say it. Material written answer-first is quicker to write but leaves the reader nothing to attach the answer to.

Discovery costs time, though. Pick the mode that fits.

## Pick the mode

- **Full discovery**: for teaching that is expensive or deliberate (a training deck, a workshop, a chapter, onboarding many people). Storyboard first, the person's OK on the running order, then build.
- **Direct draft**: for a short explainer, a slide edit or a restructure of a few paragraphs. Write a draft that is easy to change, in a clear direct structure, with one sample task suited to the audience. Show it; adjust from the reaction. No storyboard approval needed.
- **Operational instructions** (a runbook, a how-to, a checklist): lead with what to do, then explain why. Discovery order would hide the steps a reader needs in a hurry.

## Learn the reader and the person's needs

Before you outline, read what you know about the audience and about the person who asked. People have their own needs, for example short plain sentences, more pictures and fewer words, a reading level, or a language. Learn them from that person, keep them in your notes, and apply the ones that hold. The layout examples in this skill (word limits per shape, hidden old slides, title cards) are examples of such needs, not rules for everyone.

## Full discovery: the storyboard

Outline like a book before you build. Write one block per page or slide with the template in `references/storyboard-block.md`: what the reader wonders, sees, understands, the question it leaves, and the speaker line. Check the chain: the question each block leaves must be the one the next block answers.

Story order (adapt it; it is a shape, not a script):
1. **A real case**, with its source. Open on the event, not a definition. If no real case may be used, write an illustration and label it as one.
2. **A question**: one bad day, or a pattern? Show the evidence.
3. **The obvious fixes**, each shown failing, with evidence. Present them as things that were tried, not as straw men.
4. **What a skilled person does** that the failing fixes lack.
5. **The theory**, from scratch, often clearest in people and teams first.
6. **The ideal**, in one picture.
7. **The general rule.**
8. **The specific system case** (for example software or AI agents).
9. **The answer.** The reader can now say it before you do.
10. **The build detail**: parts, data, one run step by step, tests.

Early titles are questions or observations, not the solution.

## Write from scratch, in general words

- Define every term at its first use, in plain words, in the same or the next sentence. First use is wherever the word first appears in the order the reader meets it, including titles and labels. Any form of the word counts.
- Each piece is read on its own: a term defined in the deck is defined again in the document.
- Use role words ("the manager", "the coordinator", "helper agents"). Team and system names go in labelled example boxes, or are introduced by their plain role first ("the program that copies new records in, called the loader here").
- One word per idea.

## Visuals

- **Native and editable:** build visuals from the tool's own shapes, connectors and text, not pasted images of other material. Native shapes stay editable by the person and readable by other tools. (Examples: shapes and connectors in a slide editor; a drawn table rather than a screenshot of one.)
- **True:** draw each input next to the step that uses it, and check that no arrow or input implies something false; drawing one input when five exist misleads.
- **Fit the shape to the content:** a timeline for time, a loop for a cycle, a grid for a comparison.
- **One idea per slide**, readable without another slide open.
- Optional choices, if they suit the person: a word budget per shape with the rest in speaker notes; keeping a replaced slide hidden next to its new version so they can compare; part title cards; matching section titles between a document and a deck.

## Evidence

- A clickable source in the sentence that uses it. Numbers carry their source at first use, or "source not given".
- Mark analogies as analogies, and illustrations as illustrations. Mark claims that failed replication.
- Quotes are checked word for word against the record.

## Hand-off: the ready gate

Before the material reaches the person, run the ready-gate skill (or its steps if it is not installed):
1. Render and look at every changed page or slide yourself.
2. For full discovery: one newcomer test with a new agent and a bar set before the run. The practice task counts more than the ratings. For a direct draft, your own look is usually enough.
3. Before sending material to any reviewer: minimum material, secrets removed, an allowed model or person, and a clean export (hidden slides and speaker notes travel inside exported files).
4. Report each check: who ran it, on which version, the result, the bar. Report only results you received. Use "confirmed ready", "failed a named check" or "unverified; don't rely on it yet".

## Stop rule

- Storyboard: one pass by you, then the person's OK. Direct draft: show it; adjust from the reaction.
- Newcomer tests: at most three rounds in total, a new agent each time. If two rounds bring no gain, try a different form (a different opening, order or visual) instead of another patch. At the cap, send the best version with its scores and the bar it missed.
- Length is a risk. Cut repeats before you add pages.

## Illustrative example (synthetic)

Topic: why hand-offs between teams fail.

Answer-first (weak): slide 1 "Use a written hand-off checklist", then ten slides of reasons.

Discovery (strong): slide 1, a request that was due by midday and was still being chased in the evening (illustration). Slide 2: one bad day or a pattern? A count over a month. Slides 3-5: a reminder, a rule, a second owner, each shown failing. Slide 6: what a good assistant does that none of these do (keeps the exact words, checks back before the deadline). Slides 7-8: the theory in people, then teams. Slide 9: the reader already expects the answer. Slide 10: the answer, then how it is built.

## What good looks like

- [ ] The mode fits the work; runbooks lead with the steps.
- [ ] Full discovery: a storyboard exists before the build, each block ends on the question the next one answers, and the answer comes after the failing fixes.
- [ ] No term is used before its definition; internal names appear only in labelled examples or after their plain role.
- [ ] Visuals are native and editable; every arrow and input is true.
- [ ] Layout choices follow the person's known needs, not a fixed rule.
- [ ] Every factual claim has an in-place source or a "not checked" mark; illustrations are labelled.
- [ ] The ready-gate hand-off ran, within the round cap, and each check names who ran it on which version.
