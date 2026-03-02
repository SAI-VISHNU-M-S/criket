import os
import uuid
import shutil
from pathlib import Path
from pydantic import BaseModel
from fastapi import FastAPI, UploadFile, File, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

# Ensure the import path is correct based on your folder structure
from backend.shot_analyzer import process_video

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)

# Setup paths
BASE_DIR = Path(__file__).resolve().parent.parent # Adjusted for backend/ folder
UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "outputs"
REPORT_DIR = BASE_DIR / "reports"

for folder in [UPLOAD_DIR, OUTPUT_DIR, REPORT_DIR]:
    folder.mkdir(parents=True, exist_ok=True)

app.mount("/outputs", StaticFiles(directory=OUTPUT_DIR), name="outputs")
app.mount("/reports", StaticFiles(directory=REPORT_DIR), name="reports")

# Simple In-Memory DB
users_db = {}

# --- Pydantic Models for JSON parsing (Fixes 422 Error) ---
class AuthSchema(BaseModel):
    username: str
    password: str
    email: str = None # Optional for login

@app.post("/register")
async def register(user: AuthSchema):
    if user.username in users_db:
        raise HTTPException(status_code=400, detail="User already exists")
    users_db[user.username] = {"password": user.password, "email": user.email}
    return {"message": "Success"}

@app.post("/login")
async def login(user: AuthSchema):
    # This now accepts JSON, matching your frontend fetch call
    stored_user = users_db.get(user.username)
    if not stored_user or stored_user["password"] != user.password:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    return {"message": "Success", "user": user.username}

@app.post("/analyze")
async def analyze_video(request: Request, file: UploadFile = File(...)):
    file_id = str(uuid.uuid4())
    input_path = UPLOAD_DIR / f"{file_id}_{file.filename}"
    output_filename = f"out_{file_id}.mp4"
    output_path = OUTPUT_DIR / output_filename
    report_filename = f"report_{file_id}.pdf"
    report_path = REPORT_DIR / report_filename
    
    with input_path.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    # process_video returns (is_compact, feedback_list)
    is_appropriate, feedback = await run_in_threadpool(
        process_video, str(input_path), str(output_path), str(report_path)
    )
    
    base_url = str(request.base_url).rstrip("/")
    return {
        "video_url": f"{base_url}/outputs/{output_filename}",
        "report_url": f"{base_url}/reports/{report_filename}",
        "is_appropriate": is_appropriate,
        "feedback": feedback
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8001, reload=True)