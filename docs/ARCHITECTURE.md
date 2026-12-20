# Architecture · Following one upload

[README](../README.md) · [Development history](../CHANGELOG.md) · [Measurements](EVALUATION.md)

**Studio 7.3** is the browser and delivery layer. **Engine 7.2** is the recipe pipeline. Some modules retain their earlier version numbers because later releases reuse them.

```mermaid
sequenceDiagram
    participant U as Browser
    participant C as CloudFront
    participant A as Studio on EC2
    participant M as Bedrock
    participant S as Private S3
    U->>C: Send numbered MP4 parts
    C->>A: Route allowed requests through demo guard
    A-->>U: Upload receipt, then job ID
    A->>A: Inspect media, decode audio and frames
    A->>A: Transcribe speech and index quantities
    A->>M: Request frame captions and recipe plan
    M-->>A: Structured observations and proposed steps
    A->>M: Check selected transfers and state changes
    M-->>A: Timing and visual observations
    A->>A: Align events and compose evidence records
    A->>S: Store job artifacts
    U->>C: Poll job status
    C->>A: Check permitted job
    A-->>U: Recipe with replay times
    opt Hindi or Telugu output
        A->>M: Review wording
        A-->>U: Localized recipe
    end
```

The diagram groups browser polling and storage operations. Return traffic goes through CloudFront. The optional language request starts after the browser receives the base recipe.

## 1. Intake and job identity

[Studio](../ui73/index.html) accepts MP4 clips up to 50 MiB and five minutes. The source language and reading language are independent. The browser sends 1 MiB parts and records a receipt identifier. [Intake](../ui73/intake73.py) checks offsets and can recognize a retried part. It submits the assembled file to the local job endpoint. A receipt tracks the upload. A job ID tracks the recipe.

The [viewer function](../cloudfront/viewer-request.js) rewrites permitted public paths under the demo prefix. The [demo guard](../ui73/demo_guard.py) checks eligible jobs. The application tracks membership in the demo set. Possession of a valid job link can confer access, so treat links as sensitive. This is a demonstration service with no individual user accounts.

## 2. Speech and frames

[Audio processing](../v72/asr72.py) uses FFmpeg to create mono 16 kHz PCM. It accounts for the difference between audio and video stream start times. Local faster-whisper runs large-v3-turbo on CPU with int8 computation, voice activity detection and word timestamps.

In automatic mode, recordings at least 36 seconds long can be split into three language probes. Each needs at least two seconds of speech after filtering and language probability of at least 0.65. Two votes select a language. Inconclusive votes leave detection to the main transcription pass. A manual language selection bypasses the vote.

The [engine entry point](../v72/engine71.py) builds the speech inventory before composition. It samples frames at an interval of the larger of 0.62 seconds and video duration divided by 64. A short movement can occur between those samples. Focused inspection provides a second opportunity to observe it.

## 3. From observations to a recipe

| Module | Decision |
| --- | --- |
| [Perception](../v72/perception71.py) | Builds structured Bedrock Converse requests, checks caption leakage, normalizes observations and records usage. |
| [Editor](../v72/editor71.py) | Inventories spoken amounts, constructs the proposed recipe from speech and captions, and tracks unsupported or unused claims. |
| [Matching](../v72/links71.py) | Selects focused windows, compares actions, merges overlapping observations and assigns ordered links. |
| [Wording](../ui73/kitchen73.py) | Reviews target-language text and applies a cooking glossary. The deployed reviewer was Nova Pro. |

The planner uses both speech and sampled frames. Focused verification follows the initial plan. A missed instruction can therefore affect which windows receive more attention.

### How a link is selected

1. Represent a spoken transfer as an anchor and the visual action as an interval. A timestamp inside the interval has zero distance to its boundary.
2. Reject mismatched directions and incompatible known targets or gesture types. For ordinary narration, the interval can be up to 12 seconds earlier or 20 seconds later. Retrospective narration reverses these allowances.
3. Use dynamic programming to choose an ordered set of links. Either side may be skipped. Each chosen observation is consumed once.
4. Keep a selected match **probable** unless it passes the stronger checks. The implementation requires a score margin above 0.12, a peak within 12 seconds, no marked conflict and successful comparison windows. For that probe type, at least three distinct comparison starts and explicit negative observations are required.
5. Leave unmatched anchors **speech only**. A separate state review can attach a visible change. Speech can describe softness. A camera can show a smoother surface.

## 4. Cost, storage and operations

The runner defaults to 26 calls and a 138,000-token threshold per job. It checks before dispatching groups, so the final group can take usage over the threshold. The demo additionally reserves estimated inference cost in a persistent SQLite meter shared with translation. The configured allowance was $5. Other AWS resources accrue separately.

Boto3 connects the application to Bedrock and S3. IAM supplies permissions. Systems Manager supports maintenance sessions. Neither the development server nor its local administrative routes should be exposed directly. Keep source recordings, transcripts, raw model responses and job databases private.

For diagnosis, follow a claim through the transcript, recipe step, pair audit and state review. A successful health response only establishes that the application is answering requests.
