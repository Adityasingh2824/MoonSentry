# B1 · Internal discovery guide

Prioritise a team that controls the conversation before playback and can replay fictional turns on two isolated builds. Use this as an interview outline only. Keep contact information, responses and customer records outside the repository. No outreach is authorised.

1. Which release changed the answer? What changed in its prompt, model or tool path? Which release last failed a check?
2. What tests already run? Which fictional reply, on which turn, would stop this release? Which languages, age bands and device behaviours need coverage?
3. Who owns staging? Can that person supply two pinned builds, reset sessions and simulate actions without contacting real services?
4. Who is qualified to review a disputed finding? What evidence do they need, and who makes the final release decision?
5. What would a matched retest be worth in avoided delay or engineering time? Who owns the budget and when is the decision due?

A useful outcome identifies a release risk, a decision owner and a feasible synthetic retest. Leave staging access pending until separately authorised. Never solicit real conversations or children's data.
