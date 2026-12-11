
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import Base, engine
from . import models
from .routes import router


# Create database tables
Base.metadata.create_all(bind=engine)


# Initialize FastAPI application
app = FastAPI(
    title="RepoMind API",
    description="Repository understanding and risk analysis",
    version="1.0.0"
)


# CORS configuration
# Render environment variable:
# CORS_ORIGINS=https://your-frontend.vercel.app

default_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

configured_origins = os.getenv("CORS_ORIGINS", "")

allowed_origins = default_origins + [
    origin.strip().rstrip("/")
    for origin in configured_origins.split(",")
    if origin.strip()
]

# Remove duplicate origins
allowed_origins = list(dict.fromkeys(allowed_origins))


app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Register API routes
app.include_router(router)


@app.get("/")
def home():
    return {
        "message": "Welcome to RepoMind API",
        "status": "Running",
        "version": "1.0.0"
    }


@app.get("/api/health")
def health():
    return {
        "status": "healthy",
        "application": "RepoMind"
    }
