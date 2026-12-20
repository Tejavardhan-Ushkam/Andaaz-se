# Andaaz Se · Family recipes you can replay

[**Try the live Studio**](https://dtkutvqky2ni1.cloudfront.net/) · [How it works](#how-it-works) · [Run locally](#run-locally) · [Testing](#testing)

> “थोड़ा सा पानी डालो।” Add a little water.  
> How much is *a little*? Replay the pour and watch how the dough changes.

When someone teaches a family recipe, their hands often finish the sentence. Andaaz Se brings that part of the lesson into a recipe you can follow on your phone. A first-time cook can read a step, check the original clip, and decide whether to keep going or ask the cook.

**English · हिन्दी · తెలుగు** | AWS Winter Build | Studio 7.3 · Engine 7.2

## Try it with a cooking clip

1. Select an MP4 you have preferably, up to 5 minutes and within 500 MiB only.
2. Choose the language spoken in the video or use auto-detection. Select the recipe language independently.
3. Compare an ingredient with its spoken amount. Open a cooking step and replay the relevant moment.
4. Look for a change in texture or colour. If a measurement is missing, check the clip or ask the cook.
5. Switch languages or save the recipe as text.

The hosted demo has a shared processing allowance. Uploaded media and derived results can be stored on AWS. Avoid private or sensitive recordings.

## What the evidence means

| Label | How to read it |
| --- | --- |
| Spoken | The instruction comes from narration. |
| Possible match | A nearby action may correspond to the words. Replay it to check. |
| Motion supported | Visual checks support the movement. They do not establish an exact weight or volume. |

A cook may announce an addition before pouring it. The pipeline considers timing, direction and destination. It also checks whether a repeated quantity is a recap. A second mention of “two tablespoons” should not automatically double the seasoning. General cooking tips are labelled separately.

## Development notes

[Version history](CHANGELOG.md) · [Architecture](docs/ARCHITECTURE.md) · [Experiments](docs/EXPERIMENTS.md) · [Evaluation](docs/EVALUATION.md) · [Open problems](docs/CHALLENGES.md)

Follow the [pinch of salt experiment](docs/EXPERIMENTS.md) from a missed step to a close-up replay, or inspect the [ten-upload evaluation](docs/EVALUATION.md) to see where the matching still falls short.

## How it works

```mermaid
flowchart TD
    A[Browser] --> B[CloudFront viewer request]
    B --> C[FastAPI on EC2]
    C --> D[Private S3 storage]
    C --> E[FFmpeg and ffprobe]
    E --> F[Local multilingual Whisper]
    F --> G[Timed speech and quantities]
    E --> H[Sampled frames and motion crops]
    H --> I[Amazon Bedrock Nova]
    G --> J[Evidence alignment in Python]
    I --> J
    J --> K[Recipe steps and replay times]
    K --> L[Language review and glossary]
    L --> A
```

- **CloudFront** serves the public entry point. The viewer-request function maps permitted Studio paths to guarded demo routes.
- **EC2** runs the application, chunked uploads, FFmpeg and local speech recognition using faster-whisper. A job receipt lets the browser track processing.
- **Amazon Bedrock** handles image descriptions, focused evidence checks, recipe composition and language review with Nova Lite and Nova Pro through Boto3.
- **Amazon S3** stores media and processing artifacts. IAM roles provide service access. Systems Manager supports remote operations.
- **Python** matches actions to speech and tracks unresolved quantities. The demo guard limits estimated inference usage. Its meter is not a billing guarantee.

## Run locally

Use Linux, FFmpeg with ffprobe and a Python environment compatible with the [deployed dependency versions](requirements.txt). The deployment snapshot reported Python 3.14.4. Live processing requires AWS access and can incur charges.

```bash
sudo apt-get update
sudo apt-get install -y ffmpeg python3-venv
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export ANDAAZ_BUCKET='your-own-private-bucket'
bash run-local.sh
```

Open [localhost on port 8010](http://127.0.0.1:8010/). Use an instance role or AWS SDK credentials for your own S3 bucket and Bedrock model access in us-east-1. The first transcription may download model weights. One worker on port 8010 is required by the local upload bridge.

Keep the development service on loopback. The hosted site uses a separate origin configuration and CloudFront routing. The viewer function alone does not secure a directly exposed origin. Use a private bucket and define a retention policy for uploaded media and job results.

## Testing

```bash
source .venv/bin/activate
bash check-offline.sh
```

The offline suites use fixtures, synthetic media and simulated model responses. They exercise quantity handling, transfer matching, language checks and upload retries. They do not measure accuracy on unseen videos.

## Source guide

| Path | Purpose |
| --- | --- |
| [studio/server72.py](studio/server72.py) | Deployed FastAPI server with a configurable private bucket |
| [ui73/](ui73/) | Studio interface, language editor, intake and demo guard |
| [v72/engine71.py](v72/engine71.py) | Active 7.2 recipe pipeline, retaining its earlier filename |
| [v72/links71.py](v72/links71.py) | Speech and gesture alignment |
| [v72/perception71.py](v72/perception71.py) | Structured Bedrock requests and evidence validation |
| [cloudfront/viewer-request.js](cloudfront/viewer-request.js) | Exported public CloudFront function |

## Limitations and release scope

The result is a draft. Overlapping speech, ambiguous references or obscured hands can cause missing steps. In one vada clip the recipe omitted putting the batter into oil. Confirm safety-critical actions, temperature and doneness independently.

This repository starts with a source snapshot of the deployed application. Its history records publication and documentation. No earlier Git history was found on the server. Private videos, job records, credentials and live infrastructure configuration are excluded. The deployment-specific bucket literal is supplied through ANDAAZ_BUCKET in the public copy.
