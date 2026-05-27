from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from src.api import upload, clean, impute, download
import os

app = FastAPI(title="Clinical Data Cleaner API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

os.makedirs("data", exist_ok=True)
os.makedirs("output", exist_ok=True)

app.include_router(upload.router, prefix="/api", tags=["upload"])
app.include_router(clean.router, prefix="/api", tags=["clean"])
app.include_router(impute.router, prefix="/api", tags=["impute"])
app.include_router(download.router, prefix="/api", tags=["download"])

@app.get("/")
def root():
    return {"message": "Clinical Data Cleaner API", "version": "1.0.0"}
