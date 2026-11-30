# simplewebUI

A lightweight, self-hosted web interface for local LLMs—built as a minimal alternative to Open WebUI. Runs rootless on **Podman** with zero frontend build steps and keeps everything self-contained in a single project directory.

## Features

- **Podman-First:** Designed for rootless Podman with SELinux-compatible volume mounts (`:Z`) and host networking.
- **Zero Frontend Bloat:** Plain HTML, CSS, and vanilla JavaScript—no Node.js, npm, or bundlers required.
- **Live Streaming:** Real-time token streaming via Server-Sent Events (SSE) with mid-stream stop/abort support.
- **Persistent Chat History:** Conversations are stored locally in a single SQLite database (`data/chats.db`) with a collapsible sidebar to browse, switch, and delete chats.
- **Rich Markdown & Code:** Renders tables, blockquotes, and syntax-highlighted code blocks (`marked.js` + `highlight.js`) with one-click copy buttons.
- **OpenAI-Compatible:** Connects to Ollama out of the box, or any local inference server exposing `/v1/chat/completions` (e.g., `llama.cpp`, vLLM).

## Tech Stack

- **Backend:** Python, FastAPI, Uvicorn, HTTPX
- **Frontend:** Vanilla HTML/CSS/JS, `marked.js`, `highlight.js`
- **Database:** SQLite
- **Container:** Podman

## Project Structure

```text
simplewebUI/
├── Containerfile
├── requirements.txt
├── app.py
├── data/               # Persistent SQLite database (chats.db)
└── static/
    └── index.html
```

## Quick Start

### Prerequisites

- [Podman](https://podman.io/) installed
- [Ollama](https://ollama.com/) (or another OpenAI-compatible local LLM server)

### 1. Build & Run

Clone the repository and start the container from inside the project directory:

```bash
git clone https://github.com/<your-username>/simplewebUI.git
cd simplewebUI
mkdir -p data

podman build -t simplewebui .

podman run -d \
  --name simplewebui \
  --network=host \
  --restart=unless-stopped \
  -v "$(pwd)/data:/app/data:Z" \
  -e LLM_BASE_URL=http://127.0.0.1:11434/v1 \
  simplewebui
```

_(Optional)_ Enable automatic container startup on login:

```bash
systemctl --user enable --now podman-restart.service
```

### 2. Start Ollama & Chat

#### Local-Only Hosting (Recommended)

Binds Ollama to `127.0.0.1` so it is only accessible from your machine and not exposed to your local network.

- **With GPU:**
  ```bash
  CUDA_VISIBLE_DEVICES=0 OLLAMA_HOST=127.0.0.1:11434 ollama serve
  ```
- **Without GPU (CPU-only):**
  ```bash
  OLLAMA_HOST=127.0.0.1:11434 ollama serve
  ```
  _(If you have a GPU installed but want to force CPU-only mode, prepend `CUDA_VISIBLE_DEVICES=""` to the command above.)_

#### Network-Wide Hosting (Optional)

If you want other devices on your local network to access your Ollama server, bind to `0.0.0.0` instead:

- **With GPU:**
  ```bash
  CUDA_VISIBLE_DEVICES=0 OLLAMA_HOST=0.0.0.0:11434 ollama serve
  ```
- **Without GPU (CPU-only):**
  ```bash
  OLLAMA_HOST=0.0.0.0:11434 ollama serve
  ```

Open **`http://127.0.0.1:8000`** in your browser, select a model from the dropdown, and start chatting.

## Configuration

| Environment Variable | Default                     | Description                                          |
| :------------------- | :-------------------------- | :--------------------------------------------------- |
| `LLM_BASE_URL`       | `http://127.0.0.1:11434/v1` | Base URL for your OpenAI-compatible inference server |

## Updating

After editing `app.py` or `static/index.html`, rebuild and replace the container (your `data/chats.db` history is preserved):

```bash
podman build -t simplewebui . && \
podman rm -f simplewebui && \
podman run -d \
  --name simplewebui \
  --network=host \
  --restart=unless-stopped \
  -v "$(pwd)/data:/app/data:Z" \
  -e LLM_BASE_URL=http://127.0.0.1:11434/v1 \
  simplewebui
```
