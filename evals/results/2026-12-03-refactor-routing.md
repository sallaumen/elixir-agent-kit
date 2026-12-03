# Choosing a workflow when a convention already exists

Six [requests](../fixtures/refactor-routing/requests.txt) describe the same
refund module. Every version mentions cutoff decisions, clock reads and ledger
writes. Each pair changes one fact. The expected routes and the evidence for
each were fixed before a reviewer saw the cases.

| Pair | Changed fact | Expected first step |
|---|---|---|
| L / V | The two context owners have accepted the proposed convention (L) or are still deciding (V). | L uses `house-patterns` to identify the accepted source and compare sites. V uses `architecture-review` to trace the operation and decide a convention across contexts. |
| T / W | The two contexts dispute who sets the cutoff (T) or agree that Returns owns it (W). | T uses `architecture-review` to resolve the owner. W uses `functional-refactoring` to inventory the clock and writes, pin the effects at the public seam and test the decision with values. |
| P / Y | With the same written convention, the user requests plain-value decision tests (P) or evidence of conformance and exceptions (Y). | P uses `functional-refactoring` to isolate and exercise decisions. Y uses `house-patterns` to compare sites against the written rule and explain each exception. |

## Procedure and findings

The baseline was `ee67cd33bd28cc38eba86c943e0b134f84bc5112`. A disposable
Mix consumer fetched the Git revision, installed the generic adapter and passed
`mix agent_kit.check`. A fresh Codex Work agent was directed to the consumer's
`AGENTS.md`, its generated index, the linked library and the six labeled prompts.
It received all six in one session, without the pairs, expected routes or
grading notes. It supplied one primary choice, a competing choice, its reason
and its first artifact for each request.

The baseline reviewer matched all six routes and distinguished the expected
artifacts. On P it identified tension between the house-patterns description of
a functional refactor with no project pattern and the functional workflow's
criterion of decisions testable with plain values. It chose the latter because
the written convention alone supplied no deviation to investigate. On L it
would first locate the accepted proposal before classing anything as drift.

The candidate changes the routing guide and the house-patterns boundary to
explain how to choose when both signals appear. The trigger for each catalog
entry and the scope of the workflows stay the same.

A second fresh reviewer received the same six prompts and reading instructions
in a separate consumer installed and checked at the candidate revision. It
matched all six routes. For P it chose a function inventory with clock reads,
cutoff decisions and writes. For Y it chose a rule card followed by a table of
sites and exceptions. It identified the common hidden-input symptom and used the
new ownership and evidence paragraph to distinguish the requests. It also
flagged that L still needs a recognizable source for the owners' decision.

These were new, blind routing evaluations on reused synthetic requests.
Each reviewer saw the whole set, so the six choices are correlated. Both
matched the key on all six. The candidate clarified the justification, with
no observed improvement in the count. The exercise measured a guided workflow
choice. It did not test automatic client discovery or execution of a refund
refactor.
