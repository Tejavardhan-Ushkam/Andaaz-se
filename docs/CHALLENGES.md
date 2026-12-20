# Challenges · Where a recipe can go wrong

[README](../README.md) · [Experiment notes](EXPERIMENTS.md) · [Evaluation](EVALUATION.md)

## A missing action matters more than polished wording

A later hosted vada result introduced a bowl of urad dal but missed transferring the portions into oil. The V7.1 replay had included that instruction. A good result on a saved run cannot guarantee that the next upload will recover every essential action.

**For a cook** — replay the preparation and frying sequence before following the recipe. If the transfer, heat setting or readiness condition is missing, confirm it with the original cook. A clip alone cannot establish a safe internal temperature.

**For a maintainer** — find the earliest point where the action disappears. Check the transcript, proposed steps, visual candidates, pair audit and final wording in order. The hosted observation alone does not identify the failing stage.

## Failure patterns and current handling

| Observed problem | Current design response | What still needs checking |
| --- | --- | --- |
| The V5.4.2 vada recording was expected in Hindi and detected as English. | Manual source language selection and multi-window voting for longer recordings. | Short clips and code-switching can still confuse recognition. |
| A spice recap became another addition. | Track quantity mentions and identify recaps before composition. | Two genuine pours of the same ingredient must stay distinct. |
| A model called a plate a heaped spoon. | Inspect focused views and check the transfer against other windows. | Two models can agree on a wrong object. A spoon shape cannot prove volume. |
| The oil narration was split across pauses. | Consider intervals on either side of speech and preserve chronological order. | A matching timestamp can still correspond to spreading oil rather than pouring it. |
| Eggshell, pan and stove appeared in an ingredient list. | Classify ingredient roles and separate equipment and discarded material. | Context matters. A peel can be discarded in one dish and grated into another. |
| A late frying instruction became a direction to cut vegetables in Telugu. | Preserve original playback, review translated wording and apply a cooking glossary. | A faithful translation of a faulty source transcript can still be wrong. |
| A completed job left the browser showing upload progress. | Upload parts, store a receipt and poll the resulting job. | Test reconnection after a tab reload and distinguish upload completion from cooking analysis. |

## Three distinctions that guide the interface

**Amount and gesture.** If the cook says one teaspoon, keep the spoken unit. A nearby spoon motion can help a learner see the technique. A vague phrase alone cannot justify an exact conversion.

**Appearance and readiness.** A smoother dough surface can be visible. Softness is a tactile judgment. Keep the speaker’s stopping instruction separate from what the image shows.

**Confidence and coverage.** An empty gesture list can reflect a missed action, an incomplete response or an intentional rejection. In a V5.3.1 run, a model described mixing and a trail on the pan, yet the state review found no unique process. Inspect the reason before weakening a check.

## Language examples from Studio checks

| Intent | Hindi | Telugu |
| --- | --- | --- |
| Reduce the heat slightly | आँच थोड़ी कम करें। | మంట కాస్త తగ్గించండి. |
| Increase the heat slightly | आँच थोड़ी बढ़ाएँ। | మంట కాస్త పెంచండి. |
| Remove the vadas one at a time | वड़े एक-एक करके निकालें। | వడలను ఒక్కొక్కటిగా బయటకు తీయండి. |

These examples exercise [specific glossary and wording rules](../ui73/kitchen73.py). They do not constitute fluent-speaker evaluation of an entire recipe.

## Operational boundaries

- The public demo shares a processing allowance. A busy worker or exhausted meter can prevent new uploads. AWS charges outside the application meter remain separate.
- The viewer function and the application guard work together. Keep the origin private and treat job URLs as sensitive.
- Keep recordings, raw transcripts, account identifiers and detailed request logs out of public issue reports. A useful bug report gives the release, selected languages, timestamp, expected action and actual wording.
