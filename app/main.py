from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pathlib import Path

from . import models
from .database import engine
from .routers import auth_routes, chat_routes

app = FastAPI(title="Gym Chat Bot API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")

app.include_router(auth_routes.router)
app.include_router(chat_routes.router)

@app.get("/")
def root():
    return FileResponse(Path(__file__).parent / "static" / "index.html")