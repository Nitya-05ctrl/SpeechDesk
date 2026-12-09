"""Speech-to-text service: REST CRUD for transcription history + WebSocket for live transcription."""
import asyncio
import json
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from . import models, schemas
from .db import Base, DATABASE_URL, engine as db_engine, get_db
from .engine import LANGUAGE_MODES, get_engine
from .streaming import UtteranceBuffer

STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(db_engine)           # create the table on first start
    yield


app = FastAPI(title="Speech to Text", lifespan=lifespan)


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health():
    return {"status": "ok", "engine": get_engine().name, "database": DATABASE_URL.split(":")[0]}


# ---------------------------------------------------------------- CRUD: transcription history
@app.get("/api/transcriptions", response_model=schemas.TranscriptionPage)
def list_transcriptions(q: str = "", limit: int = Query(10, ge=1, le=100), offset: int = Query(0, ge=0),
                        db: Session = Depends(get_db)):
    query = select(models.Transcription)
    if q.strip():
        like = f"%{q.strip()}%"
        query = query.where(or_(models.Transcription.text.like(like), models.Transcription.title.like(like)))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(query.order_by(models.Transcription.created_at.desc(), models.Transcription.id.desc())
                      .limit(limit).offset(offset)).all()
    return {"items": rows, "total": total}


@app.post("/api/transcriptions", response_model=schemas.TranscriptionOut, status_code=201)
def create_transcription(payload: schemas.TranscriptionIn, db: Session = Depends(get_db)):
    row = models.Transcription(**payload.model_dump())
    db.add(row)
    db.commit()
    return row


def get_or_404(db: Session, transcription_id: int) -> models.Transcription:
    row = db.get(models.Transcription, transcription_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Transcription not found")
    return row


@app.get("/api/transcriptions/{transcription_id}", response_model=schemas.TranscriptionOut)
def read_transcription(transcription_id: int, db: Session = Depends(get_db)):
    return get_or_404(db, transcription_id)


@app.put("/api/transcriptions/{transcription_id}", response_model=schemas.TranscriptionOut)
def update_transcription(transcription_id: int, payload: schemas.TranscriptionIn, db: Session = Depends(get_db)):
    row = get_or_404(db, transcription_id)
    for field, value in payload.model_dump(exclude={"source"}).items():   # source never changes
        setattr(row, field, value)
    db.commit()
    return row


@app.delete("/api/transcriptions/{transcription_id}", status_code=204)
def delete_transcription(transcription_id: int, db: Session = Depends(get_db)):
    db.delete(get_or_404(db, transcription_id))
    db.commit()


# ---------------------------------------------------------------- live transcription
@app.websocket("/ws/transcribe")
async def live_transcribe(ws: WebSocket, mode: str = "auto"):
    """Client sends binary 16 kHz mono PCM16 chunks and a JSON {"type":"stop"} at the end.
    Server replies with JSON: {"type":"partial"|"final","text":...} and finally {"type":"done"}."""
    if mode not in LANGUAGE_MODES:
        await ws.close(code=1008)
        return
    await ws.accept()
    engine = get_engine()
    buffer = UtteranceBuffer()
    loop = asyncio.get_running_loop()

    async def decode(kind: str):
        audio = buffer.audio()
        try:   # run the slow model in a thread so the event loop stays responsive
            text, language = await loop.run_in_executor(None, engine.transcribe, audio, mode)
        except Exception as err:
            await ws.send_json({"type": "error", "message": f"Transcription failed: {err}"})
            return
        if text:
            await ws.send_json({"type": kind, "text": text, "language": language})

    try:
        while True:
            message = await ws.receive()
            if message["type"] == "websocket.disconnect":
                break
            if message.get("bytes") is not None:
                buffer.feed(message["bytes"])
                if buffer.should_final():
                    await decode("final")
                    buffer.reset()
                elif buffer.should_partial():
                    buffer.mark_partial_sent()
                    await decode("partial")
            elif message.get("text"):
                try:
                    command = json.loads(message["text"])
                except json.JSONDecodeError:
                    continue
                if isinstance(command, dict) and command.get("type") == "stop":
                    if buffer.speech_seen:
                        await decode("final")
                    await ws.send_json({"type": "done"})
                    break
    except (WebSocketDisconnect, RuntimeError):
        pass
