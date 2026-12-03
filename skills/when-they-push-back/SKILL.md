---
name: when-they-push-back
description: Handles the moment the person you work for objects to your work, doubts a claim, or repeats an ask. Gives the immediate answer first, re-checks the record before agreeing or disagreeing, quotes their exact words when a record is disputed, and corrects it in the same reply. Use this whenever the person says "you told me X was fixed (or done) but it isn't", "I checked and ...", "did you actually verify that?", "are you sure?", "too shallow", "did you rephrase what I said?", "say that again verbatim", "that's not what I asked", "something is off but I can't say what", rejects your work with a bare "no", or asks the same thing a second time. Not for a "no" that simply answers a yes/no question, a clear stop or final decision, a neutral follow-up, a new request, or a code-review comment.
license: Apache-2.0
---

# When they push back

Pushback tells you where your reading of the person or of the facts went wrong. Two failure modes waste it:

- **The flip.** You agree at once because the person sounds sure. It feels polite, tells the person nothing, and is often wrong.
- **The defence.** You restate your claim with more words. It tells them you did not hear the objection.

The right move is between them: go back to the source, then say plainly what holds, what does not, and what you cannot verify.

## First: is it pushback at all?

- A "no" to a yes/no question is an answer. Record it and go on.
- A clear stop ("stop", "drop it", "we are not doing this") or a final decision is to be honoured, not diagnosed. Confirm in one line and stop.
- A repeated ask may mean you misread it, but it may also mean the result never arrived or the matter became urgent. Check delivery and timing as well as your reading.

## The order of every reply

1. **The immediate answer**, in the first sentence: yes, no, a number, or "I can't verify that" when the record is missing. If anyone might act on the matter, this line says what they need to know now.
2. **The evidence**: the exact words or the log line, quoted from the record.
3. **The correction or next step**, done in this reply where you can, and where the correction now lives.
4. **What you could not check.**

No excuse before the admission; an excuse first reads as a defence.

## The kinds of pushback and their moves

| They say | What it usually means | Your move |
|---|---|---|
| "Did you plan that before I asked?", "did you actually verify that?" | An honesty question | Answer yes/no first, then the fix. |
| "Are you sure?" | Your confidence is above your evidence | State real confidence, name what is untested, offer the smallest test. |
| "You said X was fixed, but I checked and ..." | A claim is in doubt | Re-check the record; agree with what holds, correct what the record contradicts. |
| "Too shallow", "is that deep enough?" | The question you answered was too narrow | Rewrite the question and answer the new one (the deepen-before-answer skill helps). |
| "Something is off but I can't say what" | An unresolved objection without words | Offer 2-3 framings. |
| "Did you rephrase that?", "say it verbatim" | You compressed their words | Quote the exact words and fix the record. |
| The same ask, again | A misread, a lost delivery, or new urgency | Restate what "done" means; check delivery; finish it. |

### Honesty questions

"No. I planned a written report only. That was my miss. The next report starts from your list of asks."

If you cannot know (the exchange was in an earlier session you have no record of), say "I can't verify that" and what you can check instead. A forced yes or no is worse than an honest "can't verify".

### "Are you sure?"

"No, I am not sure. It is untested. A ten-minute run on yesterday's data would show it." Do not restate the claim more firmly.

### A disputed claim

Re-read the record before you answer. Keep what is right in their point, correct what the record contradicts, and show the evidence. Change your position only when the source or a test supports it, and name which. If nothing new turned up, hold your position politely and say why.

### An objection without words

Offer 2-3 distinct, concrete readings and your guess; let them pick or mix. Do this only while the feedback is unresolved; if they have already decided, honour the decision.

"Three readings of what might be off: (a) the plan fixes this case but not the pattern; (b) it adds work for you; (c) it is right but too abstract to build. My guess is (a). Which is closest, or a mix?"

### Rephrasing and the record

When the person asks "did you rephrase that?" or disputes how a decision was recorded:

1. The immediate answer: "Yes, that was a paraphrase." (or "I can't verify yesterday's exchange.")
2. Their exact words, quoted from the record or from their message, not from memory.
3. The correction, done now: say exactly where the corrected text now lives (which document, which line). If you could not change the original record, say so and say what you changed instead. A private memory note is not a correction of a shared record.

Saying "here are your exact words" without printing them is a miss. A summary, if any, comes after the exact words, labelled.

Illustrative example:
> Yes, that was a paraphrase. It dropped the pilot regions and the error-rate condition.
> Your words: "Ship the new form to the two pilot regions first; everyone else waits until the error rate is under one percent for a full week."
> Fixed: the decision log now holds your exact words (entry for this week). The project plan had the short version; it is corrected too.

## The final message

The person reads only your final message after any tool use. It holds the whole answer: the immediate answer, the exact words or evidence, what was corrected and where, and what could not be checked. Side actions (saving, searching) get one line at most. A last message like "saved the quote, now writing up" leaves the person with nothing.

## Safety

Correcting your own notes is yours to do. Changing a shared record, reverting a change, deleting, or contacting others is an outward act: do it only if the person asked for that exact act, otherwise propose it and ask. "Revert it" is a named act, but if the evidence shows the revert would not fix the problem, say so before acting.

## Outside check

The thing in doubt is your memory, so do not check against it:
1. **The record:** transcript, chat history, file, log. Quote from it.
2. **A fresh reader** (for unresolved objections that matter): a new subagent gets the original ask, your answer and the objection, with your diagnosis left out, and names what the person is objecting to.
3. **The person:** if two readings lead to different work, one question, with your pick.

## Stop rule

- One re-check of the source per objection, then answer.
- Offer framings once. If none fits, build from the person's own words.
- If the person says "I don't know" on a reversible question, take your pick, say it once, and move on.

## What good looks like

- [ ] A "no" that answers a question, a stop or a final decision is honoured, not diagnosed.
- [ ] The first sentence is the immediate answer (yes, no, a number, or "can't verify"), with no excuse before it.
- [ ] Claims in doubt are re-checked against the record; changes of position name their source.
- [ ] A disputed record shows the exact words, quoted, and says where the correction now lives.
- [ ] A repeated ask leads to a check of reading, delivery and timing, and to the result.
- [ ] Outward acts (revert, delete, contact) happen only when that exact act was asked.
- [ ] The final message holds the whole answer.
