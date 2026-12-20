# Experiments · What changed our design

[Development history](../CHANGELOG.md) · [Evaluation tables](EVALUATION.md) · [Open problems](CHALLENGES.md)

These are development observations. We reused clips while debugging, so they show how decisions changed on known examples. They cannot establish performance on unseen kitchens.

## 1. Can we distinguish a pinch from the spoon beside it?

**Clip** — An 11.06-second public YouCook2 excerpt, `c9eELn4axpg_2.mp4`. The cook pours olive oil, takes a pinch of salt and stirs. A utensil stays in the bowl.

| Trial | Observation | Decision |
| --- | --- | --- |
| V3.6 live | The transcript contained “a pinch of salt”. The recipe only retained mixing. | Check spoken amounts independently of the step planner. |
| V3.7 live | Salt returned with the spoken quantity. The focused models disagreed on spoon versus bottle. | Keep the spoken measure. Withhold the visual claim. |
| V3.8 probe | Moving inspection to 4.630–7.549 s gave Nova Pro a finger pinch at 5.881 s. Lite’s phases were incomplete. | Inspect the hand separately. |
| V3.9 crop | Both cropped views reported a pinch but returned an unknown destination. | Use the wide image to check the receiving bowl. |
| V4.0 fresh run | Both close views placed release at 6.298 s. Full-frame context supported a bowl. Replay started at 4.998 s. | Preserve “a pinch” as speech and show an explanatory gesture cue. |
| V5.4.2 output | Salt was listed without an amount. | Track regressions in ingredient amounts as well as steps. |
| V7.1 saved replay | The pinch returned as speech only. Oil had a probable visual link. | Keep the distinction visible to the reader. |

**Lesson.** A full frame can show the destination while making the moving fingers hard to see. A close-up can lose the bowl. The V4 success did not recur reliably. The [replay assertions](../v72/gate71.py) explicitly expect speech-only evidence for this pinch.

## 2. Can a visible action refine “a little”?

The V4.1 checks used simulated English and Hindi speech with saved or constructed evidence. They made no new model calls.

| Spoken input | Available evidence | Behaviour observed in the check |
| --- | --- | --- |
| Add a little salt | Speech alone | Keep “a little”. |
| थोड़ा सा नमक डालें | Compatible pinch evidence | Allow a pinch as a visual estimate. |
| Add a little salt | Insufficient visual support | Keep the vague amount. |
| Add one teaspoon of salt | A competing visual candidate | Preserve one teaspoon from speech. |

These checks isolate the quantity rule. They do not establish that a new camera angle will reveal the pinch or that a pinch has a fixed volume.

## 3. Does a second mention mean a second addition?

In clip B the speaker says two tablespoons of chili powder and one tablespoon of cumin, then repeats both. V4.2 left both ingredient amounts blank, repeated the cumin step and later assigned one tablespoon to chili powder.

V5 recognized the third speech segment as a probable recap. The V5.1 live run still proposed red pepper and mustard as separate additions. Frame review showed two pours, and the narration already named the spices. V5.3.1 held the competing additions for review. Its output retained both quantities, stirring and three additional minutes of cooking.

The V7.1 replay kept the measures and duration but omitted the separate stirring step. This is why the evaluation tracks instruction coverage independently of quantity accuracy.

## 4. Does model agreement prove an ingredient or tool?

In clip A, two V5.3.1 focus responses described a heaped spoon. The contact sheet showed a small plate tipped over the pan. Both models could agree on the wrong tool. A separate vada example made the direction problem clear. Lowering portions into oil and lifting them out can involve the same pan and similar hand positions.

The current matcher checks transfer direction and destination. It uses comparison windows to test whether the verifier calls unrelated activity a transfer. These checks can reduce false claims and also leave genuine movements unconfirmed.

## 5. Can stricter parsing improve gesture selection?

V6.1 scored seven labelled windows from a larger probe panel. The retest accepted fewer outputs, including no transfer hits.

| Output | Exact classifications | Transfer hits | False transfers | Abstained or failed |
| --- | ---: | ---: | ---: | ---: |
| Lite baseline | 2/7 | 2 | 0 | 5 |
| Pro baseline | 5/7 | 3 | 1 | 0 |
| Retest | 2/7 | 0 | 0 | 5 |

Four retest responses contained the text `POUR 8` and were rejected by that parser. Recovering a parseable label would still leave the physical action to verify.

The expanded V6.2 run reported **181 new calls, 1,978,037 tokens and 496.78 seconds** for the batch. Both omelette halves had empty link lists. A Sonnet probe returned an access error. The run did not establish how Sonnet would have compared. More calls alone did not solve the matching problem.

## 6. What did parallelism buy us?

A mocked request check took about 0.115 seconds with one worker and 0.075 seconds with two. In one V3.6 dough run with two workers, fusion took 28.296 seconds, including 15.232 seconds reported for coarse decoding. Stage measurements can overlap. Summing every timer double-counts work.

The mock shows that independent requests can overlap. A matched, repeated end-to-end trial on identical hardware would be needed to quantify production speedup. The [evaluation](EVALUATION.md) reports actual upload timings separately.
