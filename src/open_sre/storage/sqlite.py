"""SQLite chat storage implementation.

Provides persistent storage using SQLite with async support via aiosqlite.
Suitable for single-instance deployments or development.
"""

import json
from datetime import datetime
from pathlib import Path

import aiosqlite

from open_sre.storage.protocols import ChatMessage, ChatSession, ChatStore


class SQLiteChatStore(ChatStore):
    """SQLite implementation of ChatStore.
    
    Uses aiosqlite for async database access. Stores sessions and messages
    in separate tables with proper indexing for efficient queries.
    
    Args:
        db_path: Path to the SQLite database file. Use ":memory:" for
                 an in-memory database (useful for testing).
    
    Example:
        store = SQLiteChatStore("./data/chat.db")
        await store.initialize()
        
        async with store:
            session = await store.get_or_create_session("session-123")
            await store.add_message("session-123", ChatMessage(...))
    """
    
    def __init__(self, db_path: str | Path = "chat.db") -> None:
        """Initialize the SQLite store.
        
        Args:
            db_path: Path to the SQLite database file
        """
        self._db_path = str(db_path)
        self._connection: aiosqlite.Connection | None = None
    
    async def initialize(self) -> None:
        """Initialize the database and create tables if needed."""
        # Ensure parent directory exists
        if self._db_path != ":memory:":
            db_path = Path(self._db_path)
            db_path.parent.mkdir(parents=True, exist_ok=True)
        
        self._connection = await aiosqlite.connect(self._db_path)
        self._connection.row_factory = aiosqlite.Row
        
        # Enable WAL mode for better concurrent access
        await self._connection.execute("PRAGMA journal_mode=WAL")
        
        # Create tables
        await self._connection.executescript("""
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                metadata TEXT
            );
            
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                tool_call_id TEXT,
                metadata TEXT,
                FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
            );
            
            CREATE INDEX IF NOT EXISTS idx_messages_session_id ON messages(session_id);
            CREATE INDEX IF NOT EXISTS idx_messages_timestamp ON messages(session_id, timestamp);
            CREATE INDEX IF NOT EXISTS idx_sessions_updated_at ON sessions(updated_at);
        """)
        
        await self._connection.commit()
    
    async def close(self) -> None:
        """Close the database connection."""
        if self._connection:
            await self._connection.close()
            self._connection = None
    
    async def __aenter__(self) -> "SQLiteChatStore":
        """Context manager entry."""
        await self.initialize()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Context manager exit."""
        await self.close()
    
    def _ensure_connected(self) -> aiosqlite.Connection:
        """Ensure we have an active connection."""
        if not self._connection:
            raise RuntimeError("Database not initialized. Call initialize() first.")
        return self._connection
    
    async def get_session(self, session_id: str) -> ChatSession | None:
        """Get a session by ID, or None if not found."""
        conn = self._ensure_connected()
        
        async with conn.execute(
            "SELECT * FROM sessions WHERE session_id = ?",
            (session_id,)
        ) as cursor:
            row = await cursor.fetchone()
            if not row:
                return None
            
            return ChatSession(
                session_id=row["session_id"],
                messages=[],  # Don't load messages by default
                created_at=datetime.fromisoformat(row["created_at"]),
                updated_at=datetime.fromisoformat(row["updated_at"]),
                metadata=json.loads(row["metadata"]) if row["metadata"] else None,
            )
    
    async def get_or_create_session(self, session_id: str) -> ChatSession:
        """Get a session by ID, creating it if not found."""
        session = await self.get_session(session_id)
        if session:
            return session
        
        conn = self._ensure_connected()
        now = datetime.utcnow().isoformat()
        
        await conn.execute(
            "INSERT INTO sessions (session_id, created_at, updated_at) VALUES (?, ?, ?)",
            (session_id, now, now)
        )
        await conn.commit()
        
        return ChatSession(
            session_id=session_id,
            created_at=datetime.fromisoformat(now),
            updated_at=datetime.fromisoformat(now),
        )
    
    async def _update_session_timestamp(self, session_id: str) -> None:
        """Update the session's updated_at timestamp."""
        conn = self._ensure_connected()
        now = datetime.utcnow().isoformat()
        await conn.execute(
            "UPDATE sessions SET updated_at = ? WHERE session_id = ?",
            (now, session_id)
        )
    
    async def add_message(self, session_id: str, message: ChatMessage) -> None:
        """Add a message to a session."""
        await self.get_or_create_session(session_id)
        
        conn = self._ensure_connected()
        await conn.execute(
            """INSERT INTO messages 
               (session_id, role, content, timestamp, tool_call_id, metadata)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                session_id,
                message.role,
                message.content,
                message.timestamp.isoformat(),
                message.tool_call_id,
                json.dumps(message.metadata) if message.metadata else None,
            )
        )
        await self._update_session_timestamp(session_id)
        await conn.commit()
    
    async def add_messages(self, session_id: str, messages: list[ChatMessage]) -> None:
        """Add multiple messages to a session."""
        if not messages:
            return
            
        await self.get_or_create_session(session_id)
        
        conn = self._ensure_connected()
        await conn.executemany(
            """INSERT INTO messages 
               (session_id, role, content, timestamp, tool_call_id, metadata)
               VALUES (?, ?, ?, ?, ?, ?)""",
            [
                (
                    session_id,
                    m.role,
                    m.content,
                    m.timestamp.isoformat(),
                    m.tool_call_id,
                    json.dumps(m.metadata) if m.metadata else None,
                )
                for m in messages
            ]
        )
        await self._update_session_timestamp(session_id)
        await conn.commit()
    
    async def get_messages(
        self, 
        session_id: str, 
        limit: int | None = None,
        before: datetime | None = None,
    ) -> list[ChatMessage]:
        """Get messages from a session."""
        conn = self._ensure_connected()
        
        query = "SELECT * FROM messages WHERE session_id = ?"
        params: list = [session_id]
        
        if before:
            query += " AND timestamp < ?"
            params.append(before.isoformat())
        
        query += " ORDER BY timestamp ASC"
        
        if limit:
            # Get the most recent N messages
            query = f"""
                SELECT * FROM (
                    SELECT * FROM messages WHERE session_id = ?
                    {" AND timestamp < ?" if before else ""}
                    ORDER BY timestamp DESC
                    LIMIT ?
                ) ORDER BY timestamp ASC
            """
            params = [session_id]
            if before:
                params.append(before.isoformat())
            params.append(limit)
        
        async with conn.execute(query, params) as cursor:
            rows = await cursor.fetchall()
            return [
                ChatMessage(
                    role=row["role"],
                    content=row["content"],
                    timestamp=datetime.fromisoformat(row["timestamp"]),
                    tool_call_id=row["tool_call_id"],
                    metadata=json.loads(row["metadata"]) if row["metadata"] else None,
                )
                for row in rows
            ]
    
    async def delete_session(self, session_id: str) -> bool:
        """Delete a session and all its messages."""
        conn = self._ensure_connected()
        
        # Delete messages first (cascade should handle this, but be explicit)
        await conn.execute(
            "DELETE FROM messages WHERE session_id = ?",
            (session_id,)
        )
        
        cursor = await conn.execute(
            "DELETE FROM sessions WHERE session_id = ?",
            (session_id,)
        )
        await conn.commit()
        
        return cursor.rowcount > 0
    
    async def list_sessions(
        self, 
        limit: int = 100,
        offset: int = 0,
    ) -> list[ChatSession]:
        """List sessions ordered by last update time."""
        conn = self._ensure_connected()
        
        async with conn.execute(
            """SELECT * FROM sessions 
               ORDER BY updated_at DESC 
               LIMIT ? OFFSET ?""",
            (limit, offset)
        ) as cursor:
            rows = await cursor.fetchall()
            return [
                ChatSession(
                    session_id=row["session_id"],
                    messages=[],  # Don't load messages in list view
                    created_at=datetime.fromisoformat(row["created_at"]),
                    updated_at=datetime.fromisoformat(row["updated_at"]),
                    metadata=json.loads(row["metadata"]) if row["metadata"] else None,
                )
                for row in rows
            ]
