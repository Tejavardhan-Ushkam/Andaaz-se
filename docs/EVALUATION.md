# Evaluation · What the runs established

[Experiments](EXPERIMENTS.md) · [Architecture](ARCHITECTURE.md) · [Limitations](CHALLENGES.md)

**The clearest result was a useful replay link for a delayed pour.** In the second omelette clip, speech at 112.64 s matched a candidate at 114.30 s. The label remained *probable*. In the same clip, the earlier oil instruction remained *speech only*.

## How to read these results

- **V7.0 live** measured upload wall time and model tokens for each case. Times include more than the Bedrock stage.
- **V7.1 replay** processed saved V7.0 observations without new inference. The step counts, labels and notes below come from that replay.
- **Engine 7.2 and Studio 7.3** are the hosted release. These older measurements are development evidence. A fresh ten-upload benchmark for this exact deployment was not recorded.

The ten uploads cover nine source recordings. P1 and P2 split a single omelette recording. Several cases are short excerpts without the start or finish of a recipe. They test individual skills. Many of the same recordings were used to improve the implementation.

## Recorded results

| Case | V7.0 seconds | V7.0 tokens | V7.1 steps | Probable | Speech only | What the replay retained or missed |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| seasoning | 30.05 | 40,372 | 2 | 1 | 1 | About 1 tsp salt and optional extra chili. |
| dough | 210.28 | 1,431,048 | 2 | 1 | 1 | Flour, incremental water and a soft-dough stop instruction. Two claims unplaced. |
| vadas | 249.30 | 1,076,805 | 5 | 1 | 1 | Separate addition and removal. Only removal had a probable link. |
| avocado | 27.04 | 148,521 | 3 | 1 | 1 | Oil, pinch of salt, stir. Pinch came from speech. |
| A | 30.05 | 116,361 | 1 | 1 | 0 | Cumin and turmeric in the inventory. Only salt became a step. |
| B | 45.06 | 208,211 | 3 | 2 | 0 | Both measured spices and three minutes. Separate stirring step missing. |
| C | 45.08 | 196,568 | 3 | 0 | 0 | Aromatics and bell pepper. Soy sauce listed but missing as a step. |
| D | 21.03 | 39,870 | 2 | 0 | 1 | Bag the meat and pound it with a tenderizer. |
| P1 | 183.25 | 947,551 | 7 | 1 | 2 | One egg and chopped vegetables. |
| P2 | 183.26 | 985,195 | 10 | 1 | 1 | Oil spreading, egg pour, flip and serve. |

The median upload time was **45.07 s** across a range of **21.03–249.30 s**. The batch used **5,190,502 tokens**. Clip length, sampled windows and model choice vary, so token totals do not translate directly into a bill.

Across **38 replay steps**, 17 transfer records were attached to steps. Nine were probable, eight were speech only and zero were motion supported. One step can hold multiple records and many steps need no transfer. Dividing nine by 38 would give a misleading accuracy figure. One replay step had a nonempty cue field, the dough surface becoming smoother. A human usefulness rating was not recorded.

## Three links worth inspecting

| Case and action | Speech anchor | Candidate visual interval | Reading |
| --- | ---: | ---: | --- |
| B · chili powder | 3.770 s | 2.700–5.300 s | Speech falls inside the interval. The two tablespoons came from the cook’s words. |
| Dough · water | 62.433 s | 62.663–63.964 s | First visual timestamp follows the anchor by 0.230 s. The quantity remains approximate. |
| P2 · egg mixture | 112.640 s | 114.300 s | Single candidate timestamp 1.660 s later. The recording does not establish the full duration of the pour. |

These are model-linked times. They have not been independently frame-labelled as ground truth. The [saved-replay gate](../v72/gate71.py) checks these associations and the absence of an addition linked to a removal. Reproducing that specific replay requires private inputs outside this repository.

## What can be run from the public repository?

After following the [setup instructions](../README.md#run-locally), run the following from the project root.

```bash
bash check-offline.sh
```

The release preparation run recorded **165 passing regression tests across 15 suites**, followed by Studio route, language and upload checks. The tests include synthetic media, fixtures and simulated requests. The count describes software checks. It does not represent 165 real recipes or a measured accuracy rate.

| Question | Where to look |
| --- | --- |
| Does a crop retain the destination from a wider view? | [View tests](../v72/views_test.py) |
| Does alignment handle delayed actions and parser edge cases? | [Evidence tests](../v72/test71.py) |
| How are language detection and wording checked? | [Engine tests](../v72/test72.py) and [Studio checks](../ui73/checks.py) |

## A fair next evaluation

Use new recordings from several cooks. Keep all segments of a recording together. Before running the app, have an independent reviewer mark each spoken amount, action direction, visible interval and useful stopping cue. Record the selected languages and the release ID.

1. Count explicit quantities correctly paired with their ingredient, including unit and approximation. Report missing and invented amounts separately.
2. Match by action, direction and target before comparing time. Report correct links, wrong links and abstentions. Measure distance to the labelled interval.
3. Ask a cook whether the displayed cue helps them decide what to do next. Separate visual changes from spoken texture or safety claims.
4. Have fluent readers compare English, Hindi and Telugu for ingredient identity, number, heat direction and omission.
5. Report end-to-end time, retries and token usage separately for cold and cached runs.

No held-out halwa score, beginner cooking success rate or translation accuracy percentage is claimed here.
