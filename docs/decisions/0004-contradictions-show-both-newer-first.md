# 0004: Contradictions show both sources, newer first

## Status
Accepted

## Context
Design docs get rewritten per patch; older copies stay in the folder. Silently picking one hides that the rule changed.

## Decision
If the top hit's entity (e.g. `combat-rules#critical-hits`) has another chunk in the hits with different text and a different
version range, the answer says "The sources disagree", lists the newer one first with its date and versions, then the older one.
Only the top hit's entity is checked; disagreements elsewhere in the top-k are off-topic noise.
An explicit version removes the contradiction, because only one side is valid then.

## Consequences
Questions about rules that changed always surface the change. Conflict detection is per entity id, so two docs that disagree
but use different section names are not caught.
