"""Private studio routes. Do not expose without access controls."""
import json
import uuid
from pathlib import Path

from fastapi import HTTPException
from recipe_language import LANGUAGES, cached_translation, invoke_bedrock
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

SAMPLES = {"cooking": "datasets/06_cooking_720p.mp4",
           "dough": "datasets/04_dough_kneading_720p.mp4"}

def install(app, root, bucket, region):
    root = Path(root).resolve()
    assets = Path(__file__).resolve().parent / "frontend"
    app.mount("/studio-assets", StaticFiles(directory=assets), name="studio-assets")

    def read_job(job_id, name):
        try:
            return json.loads((root / str(job_id) / name).read_text())
        except FileNotFoundError:
            raise HTTPException(404, "Job artifact not found")
        except (ValueError, OSError):
            raise HTTPException(500, "Job artifact could not be read")

    def media(key):
        import boto3
        url = boto3.client("s3", region_name=region).generate_presigned_url(
            "get_object", Params={"Bucket": bucket, "Key": key}, ExpiresIn=900)
        return RedirectResponse(url, headers={"Cache-Control": "no-store",
                                              "Referrer-Policy": "no-referrer"})

    @app.get("/", include_in_schema=False)
    def studio():
        return FileResponse(assets / "index.html", headers={"Cache-Control": "no-cache"})

    @app.get("/api/media/sample/{sample}")
    def sample_media(sample: str):
        if sample not in SAMPLES:
            raise HTTPException(404, "Unknown sample")
        return media(SAMPLES[sample])

    @app.get("/api/jobs/{job_id}/media")
    def job_media(job_id: uuid.UUID):
        if read_job(job_id, "status.json").get("status") != "COMPLETED":
            raise HTTPException(409, "Job not completed")
        source = read_job(job_id, "recipe.json").get("source", "")
        prefix = f"s3://{bucket}/"
        if not source.startswith(prefix):
            raise HTTPException(404, "Media unavailable")
        key = source[len(prefix):]
        if key not in SAMPLES.values() and key != f"results/uploads/{job_id}.mp4":
            raise HTTPException(404, "Media unavailable")
        return media(key)

    @app.get("/api/jobs/{job_id}/transcript")
    def job_transcript(job_id: uuid.UUID):
        if read_job(job_id, "status.json").get("status") != "COMPLETED":
            raise HTTPException(409, "Job not completed")
        return read_job(job_id, "transcript.json")

    @app.post("/api/jobs/{job_id}/translation/{lang}")
    def translate_job(job_id: uuid.UUID, lang: str):
        if lang not in LANGUAGES:
            raise HTTPException(400, "Unsupported recipe language")
        if read_job(job_id, "status.json").get("status") != "COMPLETED":
            raise HTTPException(409, "Recipe not ready")
        recipe = read_job(job_id, "recipe.json")
        try:
            translated, cached = cached_translation(
                root / str(job_id), recipe, lang,
                lambda prompt: invoke_bedrock(prompt, region))
        except Exception as exc:
            print("Recipe translation failed:", exc, flush=True)
            raise HTTPException(502, "Translation unavailable; original recipe is still saved")
        return {"recipe": translated, "cached": cached}

    @app.get("/api/library")
    def recipe_history():
        results = []
        for folder in root.iterdir():
            if not folder.is_dir():
                continue
            try:
                identifier = uuid.UUID(folder.name)
                if read_job(identifier, "status.json")["status"] != "COMPLETED":
                    continue
                recipe = read_job(identifier, "recipe.json")
                results.append({"jobId": str(identifier), "title": recipe["title"],
                                "created": (folder / "recipe.json").stat().st_mtime})
            except (HTTPException, ValueError, KeyError, OSError):
                continue
        return sorted(results, key=lambda x: x["created"], reverse=True)[:20]
