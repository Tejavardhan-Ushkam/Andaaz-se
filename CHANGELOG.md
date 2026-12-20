# Andaaz Se · How the project evolved

[Live Studio](https://dtkutvqky2ni1.cloudfront.net/) · [Architecture](docs/ARCHITECTURE.md) · [Experiments](docs/EXPERIMENTS.md) · [Evaluation](docs/EVALUATION.md) · [Open problems](docs/CHALLENGES.md)

The first useful output was a written recipe. The turning point came when a test clip showed why the learner still needed the video. A cook poured oil, took a pinch of salt and stirred, all in eleven seconds. One build returned just the stirring step.

This is a retrospective assembled from release checks, recorded runs and the deployed source. The EC2 export contained no earlier Git history. Version headings describe development milestones, including experiments that never ran in the hosted application. The public repository begins with the [deployment snapshot and setup documentation](https://github.com/Tejavardhan-Ushkam/Andaaz-se/commit/f96f24885bcd164728c59049c6d42612a47b1a31).

## 1.x–2.x · From a video to a job

- Established the upload, media inspection, audio extraction and transcription workflow. The early prototype ran faster-whisper on the EC2 CPU.
- Kept timed transcript segments, model output and the rendered recipe separately. This let us locate an error before changing a prompt.
- Added ingredient and quantity handling, cooking instructions and evidence references. Earlier utilities still appear in [the shared engine](studio/v2_engine.py).

## 3.x · Finding the action behind the words

- Introduced coarse and focused frame inspection. The seasoning, dough and vada clips exposed the difference between observing a movement and linking it to the right step.
- Compared Nova Lite and Pro, tried concurrent requests and added checkpoint reuse. A dough run recovered bowl motion but misidentified the material as flour.
- Addressed a spoken amount split across transcript segments. The avocado clip regained the pinch of salt and the instruction to set the mixture aside.
- Re-centred the inspection window around the spoken quantity. Cropping made the fingers easier to see while hiding the destination.

## 4.x · Combining close-up and context

- Paired the crop with the full view. One fresh avocado run linked a pinch to 6.298 seconds and started replay at 4.998 seconds. Speech supplied the amount.
- Tested how a visible pinch should affect a vague quantity in English and Hindi. Kept an explicit spoken teaspoon in preference to a visual estimate.
- Evaluated four public clips covering spices, measured additions, stir-frying and tenderizing. Clip B exposed repeated quantities. Clip D exposed a generic texture instruction replacing a real technique.

## 5.x · Recovering lost instructions

- V5.0 repeated one spice addition across eight steps. V5.1 improved the saved replay, then a live run duplicated the action again and proposed unsupported ingredients elsewhere.
- V5.3 integrated earlier checks. V5.3.1 restored a lost salt instruction. The distinction between a passing recipe check and a missing gesture remained important.
- V5.4.1 separated equipment and discarded material from food. V5.4.2 adjusted transfer timing for narration split across pauses.
- A wider evaluation exposed automatic language errors, repeated steps and weak gesture coverage. [See the failure cases](docs/EXPERIMENTS.md).

## 6.x · Shadow experiments

- Evaluated speech anchors and motion proposals separately from public recipe generation. Malformed output and abstention were recorded independently.
- A stricter retest returned no transfer hits in seven scored windows. V6.2 expanded inspection, but the omelette clips still had no linked transfers in the reported run.
- These trials motivated changes to parsing, evidence matching and evaluation. They were experimental runs, not user-facing feature releases.

## 7.0–7.2 · Keeping an evidence trail

- Recorded live measurements across ten uploads. Replayed saved outputs under V7.1 to test alignment and recipe composition separately from new model inference.
- Added checks for placeholder captions, structured time intervals, direction and ordered matching. Retained distinct evidence labels and unplaced quantities.
- V7.2 uses multilingual Whisper large-v3-turbo with word timing and a multi-window language vote for longer recordings. [The replay results](docs/EVALUATION.md) predate this engine.

## Studio 7.3 · Public delivery

- Added chunked upload receipts and retries, separate spoken and recipe languages, cooking cards and wording checks.
- Kept Nova Pro as the active language reviewer after the optional editor access test failed.
- Deployed a guarded public route on CloudFront. Exported the active application from EC2, including the server and demo guard, and moved the private bucket name into configuration for publication.
- A user confirmed public access. One vada run still missed an essential frying action. That remains an explicit [release limitation](docs/CHALLENGES.md).
