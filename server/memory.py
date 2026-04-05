"""
RailVoice — Conversation Memory Manager
SQLite-backed storage for sessions, messages, and user preferences.
"""

import aiosqlite
import json
from datetime import datetime

DB_PATH = "railvoice.db"


class MemoryManager:
    """Manages conversation history and user preferences with SQLite."""

    async def initialize(self):
        """Create tables if they don't exist."""
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    last_active TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            await db.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    intent TEXT,
                    entities TEXT,
                    timestamp TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (session_id) REFERENCES sessions(session_id)
                )
            """)
            await db.execute("""
                CREATE TABLE IF NOT EXISTS recent_pnrs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    pnr TEXT NOT NULL,
                    result TEXT,
                    checked_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (session_id) REFERENCES sessions(session_id)
                )
            """)
            await db.execute("""
                CREATE TABLE IF NOT EXISTS user_preferences (
                    session_id TEXT PRIMARY KEY,
                    home_station TEXT,
                    preferred_class TEXT,
                    preferred_quota TEXT DEFAULT 'GN',
                    FOREIGN KEY (session_id) REFERENCES sessions(session_id)
                )
            """)
            await db.execute("""
                CREATE TABLE IF NOT EXISTS session_state (
                    session_id TEXT PRIMARY KEY,
                    entities TEXT DEFAULT '{}',
                    FOREIGN KEY (session_id) REFERENCES sessions(session_id)
                )
            """)
            await db.commit()

    async def create_session(self, session_id: str):
        """Create a new conversation session."""
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT OR IGNORE INTO sessions (session_id) VALUES (?)",
                (session_id,),
            )
            await db.commit()

    async def add_message(self, session_id: str, role: str, content: str,
                          intent: str = None, entities: dict = None):
        """Store a message in the conversation history."""
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO messages (session_id, role, content, intent, entities) VALUES (?, ?, ?, ?, ?)",
                (session_id, role, content, intent,
                 json.dumps(entities) if entities else None),
            )
            await db.execute(
                "UPDATE sessions SET last_active = CURRENT_TIMESTAMP WHERE session_id = ?",
                (session_id,),
            )
            await db.commit()

    async def get_context(self, session_id: str, limit: int = 10) -> list:
        """Get recent conversation context for the LLM."""
        async with aiosqlite.connect(DB_PATH) as db:
            cursor = await db.execute(
                "SELECT role, content, intent FROM messages WHERE session_id = ? ORDER BY id DESC LIMIT ?",
                (session_id, limit),
            )
            rows = await cursor.fetchall()
            return [{"role": r[0], "content": r[1], "intent": r[2]} for r in reversed(rows)]

    async def save_pnr_lookup(self, session_id: str, pnr: str, result: dict):
        """Save a PNR lookup result for the session."""
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO recent_pnrs (session_id, pnr, result) VALUES (?, ?, ?)",
                (session_id, pnr, json.dumps(result)),
            )
            await db.commit()

    async def get_recent_pnrs(self, session_id: str, limit: int = 5) -> list:
        """Get recent PNR lookups for a session."""
        async with aiosqlite.connect(DB_PATH) as db:
            cursor = await db.execute(
                "SELECT pnr, result, checked_at FROM recent_pnrs WHERE session_id = ? ORDER BY id DESC LIMIT ?",
                (session_id, limit),
            )
            rows = await cursor.fetchall()
            return [
                {"pnr": r[0], "result": json.loads(r[1]), "checked_at": r[2]}
                for r in rows
            ]

    async def get_session_entities(self, session_id: str) -> dict:
        """Get the current accumulated entities for a session."""
        async with aiosqlite.connect(DB_PATH) as db:
            cursor = await db.execute(
                "SELECT entities FROM session_state WHERE session_id = ?",
                (session_id,)
            )
            row = await cursor.fetchone()
            if row and row[0]:
                try:
                    return json.loads(row[0])
                except Exception:
                    return {}
            return {}

    async def update_session_entities(self, session_id: str, new_entities: dict):
        """Merge and save new entities into the session state."""
        current_entities = await self.get_session_entities(session_id)
        
        # Merge new_entities into current (only non-null values)
        for k, v in new_entities.items():
            if v is not None:
                current_entities[k] = v
                
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT OR REPLACE INTO session_state (session_id, entities) VALUES (?, ?)",
                (session_id, json.dumps(current_entities))
            )
            await db.commit()
