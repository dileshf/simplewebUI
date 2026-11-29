import os
import sqlite3
import json
from contextlib import asynccontextmanager
import httpx
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, StreamingResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

LLM_BASE_URL = os.getenv("LLM_BASE_URL", "http://127.0.0.1:11434/v1")
DB_PATH = "/app/data/chats.db"

def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield

app = FastAPI(lifespan=lifespan)
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/", response_class=HTMLResponse)
async def root():
    with open("static/index.html") as f:
        return f.read()

@app.get("/api/models")
async def get_models():
    try:
        async with httpx.AsyncClient() as client:
            r = await client.get(f"{LLM_BASE_URL}/models", timeout=5.0)
            return r.json()
    except httpx.ConnectError:
        return JSONResponse(
            status_code=503,
            content={"error": "Cannot connect to Ollama. Make sure ollama serve is running."}
        )

@app.get("/api/chats")
async def list_chats():
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute("""
            SELECT chat_id,
                   MIN(CASE WHEN role = 'user' THEN content END) AS title,
                   MAX(id) AS last_id
            FROM messages
            GROUP BY chat_id
            ORDER BY last_id DESC
        """).fetchall()
    return [
        {"chat_id": r[0], "title": (r[1] or "Untitled")[:40]}
        for r in rows
    ]

@app.get("/api/chats/{chat_id}")
async def get_chat(chat_id: str):
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT role, content FROM messages WHERE chat_id = ? ORDER BY id",
            (chat_id,),
        ).fetchall()
    return [{"role": r[0], "content": r[1]} for r in rows]

@app.delete("/api/chats/{chat_id}")
async def delete_chat(chat_id: str):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM messages WHERE chat_id = ?", (chat_id,))
    return {"ok": True}

@app.post("/api/chat")
async def chat(request: Request):
    body = await request.json()
    chat_id = body["chat_id"]
    model = body["model"]
    messages = body["messages"]

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO messages (chat_id, role, content) VALUES (?, ?, ?)",
            (chat_id, "user", messages[-1]["content"]),
        )

    async def stream_generator():
        full_reply = []
        async with httpx.AsyncClient(timeout=None) as client:
            async with client.stream(
                "POST",
                f"{LLM_BASE_URL}/chat/completions",
                json={"model": model, "messages": messages, "stream": True},
            ) as resp:
                async for line in resp.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    data = line[6:]
                    if data == "[DONE]":
                        break
                    chunk = json.loads(data)
                    delta = chunk["choices"][0]["delta"].get("content", "")
                    if delta:
                        full_reply.append(delta)
                        yield f"data: {json.dumps({'token': delta})}\n\n"

        with sqlite3.connect(DB_PATH) as conn:
            conn.execute(
                "INSERT INTO messages (chat_id, role, content) VALUES (?, ?, ?)",
                (chat_id, "assistant", "".join(full_reply)),
            )
        yield "data: [DONE]\n\n"

    return StreamingResponse(stream_generator(), media_type="text/event-stream")