import os
import uuid
import shutil
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, Request, Form, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

# Corrected Import
from backend.shot_analyzer import process_video

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)

# Setup paths
BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "outputs"
REPORT_DIR = BASE_DIR / "reports"

for folder in [UPLOAD_DIR, OUTPUT_DIR, REPORT_DIR]:
    folder.mkdir(parents=True, exist_ok=True)

# Static serving
app.mount("/outputs", StaticFiles(directory=OUTPUT_DIR), name="outputs")
app.mount("/reports", StaticFiles(directory=REPORT_DIR), name="reports")

@app.get("/")
async def root():
    return {"message": "Cricket AI Backend Running on Port 8001"}

@app.post("/login")
async def login(username: str = Form(...), password: str = Form(...)):
    return {"message": "Success", "user": username}

@app.post("/analyze")
async def analyze_video(request: Request, background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    file_id = str(uuid.uuid4())
    input_path = UPLOAD_DIR / f"{file_id}_{file.filename}"
    output_filename = f"out_{file_id}.mp4"
    output_path = OUTPUT_DIR / output_filename
    report_filename = f"report_{file_id}.pdf"
    report_path = REPORT_DIR / report_filename
    
    with input_path.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    # Run heavy processing in a threadpool to avoid blocking
    is_appropriate, feedback = await run_in_threadpool(
        process_video, str(input_path), str(output_path), str(report_path)
    )
    
    base_url = str(request.base_url).rstrip("/")
    return {
        "video_url": f"{base_url}/outputs/{output_filename}",
        "report_url": f"{base_url}/reports/{report_filename}" if not is_appropriate else None,
        "is_appropriate": is_appropriate,
        "feedback": feedback
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8001, reload=True)