from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .database import Base, engine
from . import models
from .routes import router

Base.metadata.create_all(bind=engine)
app = FastAPI(title="RepoMind API", description="Repository understanding and risk analysis", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.include_router(router)

@app.get("/")
def home():
    return {"message": "Welcome to RepoMind API", "status": "Running", "version": "1.0.0"}

@app.get("/api/health")
def health():
    return {"status": "healthy", "application": "RepoMind"}
