import os, uuid, subprocess, asyncio
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, Form, BackgroundTasks, HTTPException
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles

BASE=Path(__file__).resolve().parent
UPLOADS=BASE/"uploads"; OUTPUTS=BASE/"outputs"
UPLOADS.mkdir(exist_ok=True); OUTPUTS.mkdir(exist_ok=True)
JOBS={}
app=FastAPI(title="VoxLingo AI")
app.mount("/static",StaticFiles(directory=BASE/"static"),name="static")

@app.get("/",response_class=HTMLResponse)
async def home():
    return (BASE/"static"/"index.html").read_text(encoding="utf-8")

def cmd(args):
    p=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    if p.returncode: raise RuntimeError(p.stderr[-2000:] or "FFmpeg error")

def process(job_id,path,lang):
    try:
        JOBS[job_id]["status"]="transcribing"
        from faster_whisper import WhisperModel
        from deep_translator import GoogleTranslator
        import edge_tts
        model=WhisperModel(os.getenv("WHISPER_MODEL","small"),device="cpu",compute_type="int8")
        segments,_=model.transcribe(str(path),vad_filter=True)
        translator=GoogleTranslator(source="auto",target=lang)
        phrases=[translator.translate(s.text.strip()) for s in segments if s.text.strip()]
        if not phrases: raise RuntimeError("Video mein speech nahi mili.")
        voices={"hi":"hi-IN-SwaraNeural","en":"en-US-AriaNeural","gu":"gu-IN-DhwaniNeural",
        "ta":"ta-IN-PallaviNeural","te":"te-IN-ShrutiNeural","es":"es-ES-ElviraNeural",
        "fr":"fr-FR-DeniseNeural","de":"de-DE-KatjaNeural","pt":"pt-BR-FranciscaNeural",
        "ja":"ja-JP-NanamiNeural","ko":"ko-KR-SunHiNeural","ar":"ar-EG-SalmaNeural",
        "it":"it-IT-ElsaNeural","ru":"ru-RU-SvetlanaNeural","bn":"bn-IN-TanishaaNeural"}
        if lang not in voices: raise RuntimeError("Is language ki voice abhi configured nahi hai.")
        JOBS[job_id]["status"]="creating_voice"
        audio=OUTPUTS/f"{job_id}.mp3"
        async def tts(): await edge_tts.Communicate(" ".join(phrases),voices[lang]).save(str(audio))
        asyncio.run(tts())
        JOBS[job_id]["status"]="rendering"
        out=OUTPUTS/f"{job_id}.mp4"
        cmd(["ffmpeg","-y","-i",str(path),"-i",str(audio),"-map","0:v:0","-map","1:a:0",
             "-c:v","copy","-c:a","aac","-shortest","-movflags","+faststart",str(out)])
        JOBS[job_id].update(status="completed",download_url=f"/download/{job_id}",error=None)
    except Exception as e: JOBS[job_id].update(status="failed",error=str(e))
    finally: path.unlink(missing_ok=True)

@app.post("/api/translate")
async def translate(background_tasks:BackgroundTasks,video:UploadFile=File(...),target_language:str=Form(...)):
    allowed={".mp4",".mov",".mkv",".webm",".avi"}
    suffix=Path(video.filename or "").suffix.lower()
    languages={"hi","en","gu","ta","te","es","fr","de","pt","ja","ko","ar","it","ru","bn"}
    if suffix not in allowed: raise HTTPException(400,"MP4, MOV, MKV, WEBM ya AVI upload karein.")
    if target_language not in languages: raise HTTPException(400,"Unsupported language.")
    jid=uuid.uuid4().hex[:12]; path=UPLOADS/f"{jid}{suffix}"; size=0
    try:
        with path.open("wb") as f:
            while chunk:=await video.read(1024*1024):
                size+=len(chunk)
                if size>500*1024*1024: raise HTTPException(413,"Maximum upload size 500 MB hai.")
                f.write(chunk)
    except Exception:
        path.unlink(missing_ok=True); raise
    finally: await video.close()
    JOBS[jid]={"status":"queued","error":None,"download_url":None}
    background_tasks.add_task(process,jid,path,target_language)
    return {"job_id":jid,"status":"queued"}

@app.get("/api/status/{jid}")
async def status(jid:str):
    if jid not in JOBS: raise HTTPException(404,"Job nahi mila; server restart hua ho sakta hai.")
    return JOBS[jid]

@app.get("/download/{jid}")
async def download(jid:str):
    p=OUTPUTS/f"{jid}.mp4"
    if not p.exists(): raise HTTPException(404,"Video abhi ready nahi hai.")
    return FileResponse(p,media_type="video/mp4",filename=f"VoxLingo-{jid}.mp4")
