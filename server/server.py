"""
RailVoice SLM Agent — FastAPI Server
WebSocket for real-time voice agent communication + REST endpoints.
"""

import asyncio
import json
import uuid

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from agent import RailVoiceAgent
from memory import MemoryManager
from config import SERVER_HOST, SERVER_PORT, GREETING
from irctc_api import search_trains, get_pnr_status

app = FastAPI(title="RailVoice SLM Agent", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Shared instances
memory = MemoryManager()
agent = RailVoiceAgent(memory)


# ═══════════════════════════════════════════════════════════════════════════════
# WebSocket — Real-time voice pipeline
# ═══════════════════════════════════════════════════════════════════════════════

@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    session_id = str(uuid.uuid4())
    await memory.create_session(session_id)

    # Send greeting
    await ws.send_json({
        "type": "session_start",
        "session_id": session_id,
        "greeting": GREETING,
    })

    try:
        while True:
            data = await ws.receive_json()

            if data.get("type") == "message":
                user_text = data.get("text", "").strip()
                stt_latency = data.get("stt_latency", 0)

                if not user_text:
                    continue

                # Process through the multi-SLM pipeline
                async for event in agent.process_message(session_id, user_text, stt_latency):
                    await ws.send_json(event)

    except WebSocketDisconnect:
        print(f"Session {session_id} disconnected")
    except Exception as e:
        print(f"WebSocket error: {e}")
        try:
            await ws.send_json({"type": "error", "message": str(e)})
        except:
            pass


# ═══════════════════════════════════════════════════════════════════════════════
# REST Endpoints
# ═══════════════════════════════════════════════════════════════════════════════

@app.get("/api/health")
async def health():
    return {"status": "ok", "service": "RailVoice SLM Agent"}


@app.get("/api/stations")
async def get_stations():
    """List available station codes."""
    from config import STATION_CODES, CODE_TO_STATION
    return {
        "stations": [
            {"code": code, "name": name}
            for code, name in sorted(CODE_TO_STATION.items())
        ]
    }


@app.get("/api/trains")
async def get_trains(origin: str = "NDLS", destination: str = "BCT"):
    """Search trains between two stations (real-time)."""
    return search_trains(origin.upper(), destination.upper())


@app.get("/api/pnr/{pnr}")
async def pnr_status(pnr: str):
    """Direct PNR status lookup."""
    return get_pnr_status(pnr)


@app.get("/api/search")
async def search(origin: str, destination: str, date: str = None):
    """Search trains between stations."""
    return search_trains(origin.upper(), destination.upper(), date)


# ═══════════════════════════════════════════════════════════════════════════════
# Startup
# ═══════════════════════════════════════════════════════════════════════════════

@app.on_event("startup")
async def startup():
    await memory.initialize()
    print("=" * 60)
    print("  🚄 RailVoice SLM Agent — Server Ready")
    print("  📡 WebSocket: ws://localhost:7860/ws")
    print("  🌐 REST API:  http://localhost:7860/api/")
    print("=" * 60)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server:app", host=SERVER_HOST, port=SERVER_PORT, reload=True)
