"""CPU-friendly multilingual ASR using existing EC2 dependencies."""
import subprocess
import wave
from pathlib import Path

_MODEL = None
MODEL_NAME = "large-v3-turbo"

def load_model():
    global _MODEL
    if _MODEL is None:
        from faster_whisper import WhisperModel
        print("Loading multilingual Whisper Large V3 Turbo (CPU int8)...",flush=True)
        _MODEL=WhisperModel(MODEL_NAME,device="cpu",compute_type="int8",
                            cpu_threads=2,download_root=str(Path.home()/"andaaz-se"/"models"))
    return _MODEL


def decode(audio, offset=0.0, language=None):
    import numpy as np
    with wave.open(str(audio),"rb") as wav:
        if (wav.getnchannels(),wav.getsampwidth(),wav.getframerate())!=(1,2,16000):
            raise ValueError("Expected mono 16 kHz signed 16-bit PCM")
        samples=np.frombuffer(wav.readframes(wav.getnframes()),dtype="<i2").astype(np.float32)/32768.0
    if language in (None,"auto"):
        language=vote(samples,load_model())
    segments,meta=load_model().transcribe(
        samples,task="transcribe",language=language,beam_size=2,temperature=0.0,vad_filter=True,
        condition_on_previous_text=False,word_timestamps=True,
    )
    rows=[]
    for s in segments:
        if not s.text.strip(): continue
        rows.append({"start_seconds":round(max(0,s.start+offset),3),"end_seconds":round(max(0,s.end+offset),3),
            "text":s.text.strip(),"avg_logprob":round(s.avg_logprob,3),
            "no_speech_prob":round(s.no_speech_prob,3),"compression_ratio":round(s.compression_ratio,3),
            "words":[{"word":w.word.strip(),"start":round(max(0,w.start+offset),3),
                      "end":round(max(0,w.end+offset),3),"probability":round(w.probability,3)}
                     for w in (s.words or []) if w.word.strip()]})
        print(f"ASR {rows[-1]['start_seconds']:.1f}s {rows[-1]['text']}",flush=True)
    return split_long(rows),meta.language


def extract_audio(video,audio):
    subprocess.run(["ffmpeg","-nostdin","-y","-loglevel","error","-i",str(video),
                    "-map","0:a:0","-vn","-ac","1","-ar","16000","-c:a","pcm_s16le",str(audio)],
                    check=True,timeout=120)


def stream_offset(info):
    def start(kind):
        row=next((s for s in info["streams"] if s.get("codec_type")==kind),{})
        try: return float(row.get("start_time",0))
        except (TypeError,ValueError): return 0.0
    return start("audio")-start("video")

def transcribe_audio(audio,offset=0.0,language=None):
    import hashlib,json,os,tempfile
    key=hashlib.sha256(b'v72-language-vote-'+repr((language,float(offset))).encode()+Path(audio).read_bytes()).hexdigest()
    root=Path("artifacts/asr-v3")
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    path=root/(key+".json")
    if path.exists():
        try:
            data=json.loads(path.read_text())
            if isinstance(data["rows"],list) and data["rows"]:
                print("Using identical audio and language cache",flush=True)
                return data["rows"],data["language"]
        except (OSError,ValueError,TypeError,KeyError):pass
    rows,lang=decode(audio,offset,language)
    if rows:
        with tempfile.NamedTemporaryFile(mode="w",dir=root,delete=False) as f:
            json.dump(dict(rows=rows,language=lang),f)
        os.replace(f.name,path)
        for old in sorted(root.glob("*.json"),key=lambda x:x.stat().st_mtime)[:-10]:
            old.unlink(missing_ok=True)
    return rows,lang

def split_long(rows):
    """Split long ASR windows at pauses or punctuation, keeping source words in order."""
    out=[]
    for row in rows:
        words=row.get("words",[])
        if len(words)<6 or row["end_seconds"]-row["start_seconds"]<=9:
            out.append(row);continue
        start=0
        while start<len(words):
            end=start+1
            while end<len(words):
                elapsed=words[end-1]['end']-words[start]['start']
                if end-start>=3 and len(words)-end>=3 and (
                    words[end]['start']-words[end-1]['end']>=.75 or
                    (elapsed>=3 and words[end-1]['word'].endswith(('.','।','?','!'))) or
                    elapsed>=8 or end-start>=22):break
                end+=1
            span=words[start:end]
            out.append({**row,'start_seconds':span[0]['start'],'end_seconds':span[-1]['end'],
                       'text':' '.join(w['word'] for w in span),'words':span})
            start=end
    return out

def vote(samples,model):
    # Independent non-overlapping speech probes, one existing model, automatic mode only.
    import numpy as np
    from collections import Counter
    if len(samples)<36*16000:return None
    ids=[]
    for window in np.array_split(samples,3):
        try:
            _,meta=model.transcribe(window,task='transcribe',vad_filter=True,
                 beam_size=1,condition_on_previous_text=False)
            if getattr(meta,'duration_after_vad',0)>=2 and meta.language_probability>=.65:
                ids.append(meta.language)
        except (ValueError,RuntimeError,TypeError,IndexError):
            continue
    if not ids:return None
    name,n=Counter(ids).most_common(1)[0]
    return name if n>=2 else None
