"""FastAPI backend with SSE streaming + SQLite history"""

import base64, io, json, os, asyncio, threading, sqlite3, queue
import uuid
from datetime import datetime
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
from contextlib import asynccontextmanager
import uvicorn

from src.tag_matcher import load_library, match_all, match_dimension
from src import config

streams = {}
generator = None
model_lock = threading.Lock()
models_loaded = False
DB_PATH = os.path.join(config.ROOT, "conversations.db")


def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS conversations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT DEFAULT 'New Conversation',
            created_at TEXT DEFAULT (datetime('now')))""")
        conn.execute("""CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversation_id INTEGER NOT NULL,
            role TEXT NOT NULL, content TEXT DEFAULT '',
            tags TEXT DEFAULT '', image_base64 TEXT DEFAULT '',
            created_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (conversation_id) REFERENCES conversations(id))""")
        conn.commit()


def load_models():
    global generator, models_loaded
    with model_lock:
        if not models_loaded:
            from src.generator import ImageGenerator
            generator = ImageGenerator(config.ANIMAGINE_MODEL)
            models_loaded = True


class Params(BaseModel):
    steps: int = 28
    cfg_scale: float = 5.0
    width: int = 1024
    height: int = 1024
    negative_prompt: str = ""


class PromptRequest(BaseModel):
    dimensions: dict[str, str] = {}
    conversation_id: int | None = None
    params: Params | None = None


def send_event(message_id: int, data: dict):
    q = streams.get(message_id)
    if q is not None:
        q.put(data)


def run_generation(req: PromptRequest, message_id: int):
    try:
        send_event(message_id, {"status": "matching"})

        result = match_all(req.dimensions or {})
        tags = result["prompt"]
        unmatched = result["unmatched"]

        if not tags:
            send_event(message_id, {
                "status": "error",
                "error": "没有识别到任何标签，请检查各维度的输入。",
            })
            return

        p = req.params or Params()
        send_event(message_id, {
            "status": "tags",
            "tags": tags,
            "unmatched": unmatched,
            "rating": result["rating"],
        })
        send_event(message_id, {"status": "generating"})

        def on_progress(step):
            pct = min(int(step / p.steps * 100), 100)
            send_event(message_id, {
                "status": "progress", "step": step, "total": p.steps, "pct": pct,
            })

        def on_preview(step, pil_image):
            buf = io.BytesIO()
            pil_image.save(buf, format="JPEG", quality=85)
            send_event(message_id, {
                "status": "preview", "step": step,
                "image_base64": base64.b64encode(buf.getvalue()).decode(),
            })

        os.makedirs(config.OUTPUT_DIR, exist_ok=True)
        filename = f"anime_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}.png"
        output_path = os.path.join(config.OUTPUT_DIR, filename)

        image = generator.generate(
            tags, output_path,
            steps=p.steps, cfg_scale=p.cfg_scale,
            width=p.width, height=p.height,
            negative_prompt=p.negative_prompt or None,
            progress_callback=on_progress,
            preview_callback=on_preview)

        buf = io.BytesIO()
        image.save(buf, format="PNG")
        img_b64 = base64.b64encode(buf.getvalue()).decode()

        with sqlite3.connect(DB_PATH) as conn:
            conn.execute(
                "UPDATE messages SET tags=?, image_base64=? WHERE id=?",
                (tags, img_b64, message_id))
            conn.commit()

        send_event(message_id, {"status": "done", "tags": tags, "image_base64": img_b64, "path": output_path})

    except Exception as e:
        send_event(message_id, {"status": "error", "error": str(e)})


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    load_library()
    load_models()
    yield

app = FastAPI(lifespan=lifespan)


@app.get("/tag-library")
async def tag_library():
    library = load_library()
    dims = []
    for dim in library["dimensions"]:
        entry = {
            "id": dim["id"],
            "name": dim["name"],
            "placeholder": dim["placeholder"],
            "order": dim["order"],
            "tag_count": len(dim["tags"]),
        }
        if dim["id"] == "rating":
            entry["options"] = [
                {"en": t["en"], "zh": t.get("zh", [])}
                for t in dim["tags"]
            ]
        dims.append(entry)
    return dims


@app.get("/suggest")
async def suggest(dimension: str, q: str = "", limit: int = 20):
    """Return candidate tags for the autocomplete dropdown.

    Scoring: prefix match on en > zh > alias > substring match anywhere.
    """
    library = load_library()
    dim = next((x for x in library["dimensions"] if x["id"] == dimension), None)
    if dim is None:
        raise HTTPException(400, "unknown dimension")
    q = (q or "").strip().lower()
    if not q:
        return {"items": []}
    limit = max(1, min(int(limit), 50))
    scored = []
    for tag in dim["tags"]:
        en = tag.get("en", "")
        zh = tag.get("zh", []) or []
        aliases = tag.get("aliases", []) or []
        if en.lower().startswith(q):
            score = 0
        elif any(z.startswith(q) for z in zh):
            score = 1
        elif any(a.startswith(q) for a in aliases):
            score = 2
        elif q in en.lower() or any(q in z for z in zh) or any(q in a for a in aliases):
            score = 3
        else:
            continue
        scored.append((score, tag))
    scored.sort(key=lambda x: (x[0], x[1]["en"]))
    return {
        "items": [
            {"en": t["en"], "zh": t.get("zh", []), "level": t.get("level")}
            for _, t in scored[:limit]
        ]
    }


@app.post("/match")
async def match(req: dict):
    dimension = req.get("dimension")
    text = req.get("text", "")
    if not dimension:
        raise HTTPException(400, "dimension is required")
    return match_dimension(dimension, text)


@app.post("/generate")
async def generate(req: PromptRequest):
    if not models_loaded:
        raise HTTPException(503, "Models not loaded")

    conv_id = req.conversation_id
    title = ", ".join(
        v.strip() for v in (req.dimensions or {}).values() if v and str(v).strip()
    )
    if not title:
        title = "New Conversation"

    with sqlite3.connect(DB_PATH) as conn:
        if not conv_id:
            cursor = conn.execute(
                "INSERT INTO conversations (title) VALUES (?)", (title[:60],))
            conv_id = cursor.lastrowid

        conn.execute(
            "INSERT INTO messages (conversation_id, role, content) VALUES (?, 'user', ?)",
            (conv_id, title))
        cursor = conn.execute(
            "INSERT INTO messages (conversation_id, role) VALUES (?, 'assistant')",
            (conv_id,))
        assistant_msg_id = cursor.lastrowid
        conn.commit()

    streams[assistant_msg_id] = queue.Queue()
    threading.Thread(target=run_generation,
                     args=(req, assistant_msg_id),
                     daemon=True).start()

    return {"message_id": assistant_msg_id, "conversation_id": conv_id}


@app.get("/stream/{message_id}")
async def stream(message_id: int):
    async def event_generator():
        try:
            while True:
                data = await asyncio.get_event_loop().run_in_executor(None, streams[message_id].get)
                yield f"data: {json.dumps(data)}\n\n"
                if data["status"] in ("done", "error"):
                    break
        except asyncio.CancelledError:
            pass
        finally:
            streams.pop(message_id, None)
    return StreamingResponse(event_generator(), media_type="text/event-stream")


@app.get("/conversations")
async def list_conversations():
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT id, title, created_at FROM conversations ORDER BY created_at DESC"
        ).fetchall()
    return [{"id": r[0], "title": r[1], "created_at": r[2]} for r in rows]


@app.get("/conversations/{conv_id}")
async def get_conversation(conv_id: int):
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT id, role, content, tags, image_base64, created_at FROM messages WHERE conversation_id=? ORDER BY id",
            (conv_id,)).fetchall()
    return [{"id": r[0], "role": r[1], "content": r[2], "tags": r[3], "image_base64": r[4], "created_at": r[5]} for r in rows]


@app.delete("/conversations/{conv_id}")
async def delete_conversation(conv_id: int):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM messages WHERE conversation_id=?", (conv_id,))
        conn.execute("DELETE FROM conversations WHERE id=?", (conv_id,))
        conn.commit()
    return {"ok": True}


app.mount("/static", StaticFiles(directory=os.path.join(config.ROOT, "static")), name="static")

@app.get("/")
async def index():
    return FileResponse(os.path.join(config.ROOT, "static", "index.html"))

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=7860)

