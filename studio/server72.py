import os
import json
import subprocess
import threading
import uuid
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import boto3
import numpy as np

from fastapi import FastAPI, File, HTTPException, UploadFile
from faster_whisper import WhisperModel
from engine71 import generate_recipe
from asr72 import transcribe_audio, extract_audio, stream_offset

BUCKET = os.environ["ANDAAZ_BUCKET"]
REGION = "us-east-1"

ROOT = Path("artifacts/jobs")
ROOT.mkdir(parents=True, exist_ok=True)

MAX_BYTES = 50 * 1024 * 1024
MAX_SECONDS = 300

app = FastAPI(title="Andaaz Se", version="0.2")

pool = ThreadPoolExecutor(max_workers=1)
busy = threading.Lock()
model = None


def save_json(path, obj):
    temp = path.with_suffix(".tmp")

    temp.write_text(
        json.dumps(obj, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    temp.replace(path)


def status(folder, stage, **extra):
    save_json(
        folder / "status.json",
        {
            "jobId": folder.name,
            "status": stage,
            **extra
        }
    )


from typing import Literal

def resolve_source_language(key, requested="auto"):
    if requested not in ("auto", "hi", "te", "en"):
        raise ValueError("Unsupported source language")
    if requested != "auto":
        return requested
    return "hi" if key in {
        "datasets/06_cooking_720p.mp4",
        "datasets/04_dough_kneading_720p.mp4"
    } else None


def process(folder, key, local=None, source_language="auto"):

    global model

    video = folder / "video.mp4"
    audio = folder / "audio.wav"

    try:
        s3 = boto3.client("s3", region_name=REGION)

        status(folder, "PREPARING")

        if local is None:

            size = s3.head_object(
                Bucket=BUCKET,
                Key=key
            )["ContentLength"]

            if size > MAX_BYTES:
                raise ValueError("Video exceeds 50 MiB")

            s3.download_file(BUCKET, key, str(video))

        info = json.loads(
            subprocess.check_output([
                "ffprobe", "-v", "error",
                "-show_format", "-show_streams",
                "-of", "json", str(video)
            ], timeout=30)
        )

        duration = float(info["format"]["duration"])

        has_video = any(
            s.get("codec_type") == "video"
            for s in info["streams"]
        )

        if not 0 < duration <= MAX_SECONDS or not has_video:
            raise ValueError(
                "Expected a video of at most five minutes"
            )

        if local is not None:
            s3.upload_file(
                str(video), BUCKET, key,
                ExtraArgs={"ContentType": "video/mp4"}
            )

        status(folder, "TRANSCRIBING")

        rows = []
        language = None
        if any(s.get("codec_type") == "audio" for s in info["streams"]):
            extract_audio(video, audio)
            rows, language = transcribe_audio(audio, stream_offset(info), language=resolve_source_language(key, source_language))

        transcript = {
            "source": f"s3://{BUCKET}/{key}",
            "language": language,
            "duration": duration,
            "segments": rows
        }
        transcript['requested_source_language'] = source_language
        transcript['effective_source_language'] = resolve_source_language(key, source_language)

        save_json(folder / "transcript.json", transcript)

        status(folder, "FUSING")

        recipe = generate_recipe(
            transcript,
            video,
            lambda raw: save_json(
                folder / "fusion_raw.json", raw
            )
        )
        recipe["requested_source_language"] = source_language
        recipe["effective_source_language"] = resolve_source_language(key, source_language)

        recipe["speech_detected"] = bool(rows)
        recipe["language"] = language
        recipe["source"] = transcript["source"]

        save_json(folder / "recipe.json", recipe)

        for filename in (
            "transcript.json",
            "recipe.json",
            "fusion_raw.json"
        ):

            s3.upload_file(
                str(folder / filename),
                BUCKET,
                f"results/jobs/{folder.name}/{filename}",
                ExtraArgs={
                    "ContentType": "application/json"
                }
            )

        status(folder, "COMPLETED")

    except Exception as exc:

        print(
            f"Job {folder.name} failed: {exc}",
            flush=True
        )

        status(
            folder,
            "FAILED",
            error=str(exc)[:500]
        )

    finally:
        video.unlink(missing_ok=True)
        audio.unlink(missing_ok=True)
        busy.release()


def new_job():

    if not busy.acquire(blocking=False):
        raise HTTPException(
            409,
            "Another video is processing; please wait"
        )

    try:
        folder = ROOT / str(uuid.uuid4())
        folder.mkdir()
        status(folder, "QUEUED")
        return folder

    except Exception:
        busy.release()
        raise


@app.get("/health")
def health():

    return {
        "ok": True,
        "service": "andaaz-se",
        "engine_revision": "7.2",
        "busy": busy.locked(),"source_language_options": ["auto", "hi", "te", "en"]}


@app.post("/api/jobs/sample/{sample}", status_code=202)
def sample_job(sample: str, source_language: Literal["auto", "hi", "te", "en"] = "auto"):

    names = {
        "cooking": "06_cooking_720p.mp4",
        "dough": "04_dough_kneading_720p.mp4"
    }

    if sample not in names:
        raise HTTPException(404, "Unknown sample")

    folder = new_job()

    pool.submit(
        process,
        folder,
        "datasets/" + names[sample], source_language=source_language)

    return {
        "jobId": folder.name,
        "status": "QUEUED"
    }


@app.post("/api/jobs", status_code=202)
def upload_job(file: UploadFile = File(...), source_language: Literal["auto", "hi", "te", "en"] = "auto"):

    if not (file.filename or "").lower().endswith(".mp4"):
        raise HTTPException(400, "Choose an MP4 video")

    folder = new_job()
    path = folder / "video.mp4"

    try:

        size = 0

        with path.open("wb") as out:

            while chunk := file.file.read(1024 * 1024):

                size += len(chunk)

                if size > MAX_BYTES:
                    raise HTTPException(
                        413,
                        "Maximum upload is 50 MiB"
                    )

                out.write(chunk)

        if size == 0:
            raise HTTPException(400, "Empty video")

        pool.submit(
            process,
            folder,
            f"results/uploads/{folder.name}.mp4",
            path, source_language=source_language)

    except Exception:
        path.unlink(missing_ok=True)
        status(folder, "FAILED")
        busy.release()
        raise

    return {
        "jobId": folder.name,
        "status": "QUEUED"
    }


@app.get("/api/jobs/{job_id}")
def get_job(job_id: uuid.UUID):

    folder = ROOT / str(job_id)
    path = folder / "status.json"

    if not path.exists():
        raise HTTPException(404, "Unknown job")

    result = json.loads(path.read_text())

    if result["status"] == "COMPLETED":

        result["recipe"] = json.loads(
            (folder / "recipe.json").read_text()
        )

    return result


# ANDAAZ STUDIO ROUTES
from frontend_routes import install as install_studio
install_studio(app, ROOT, BUCKET, REGION)
