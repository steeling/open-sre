"""In-memory chat storage implementation.

Useful for testing and development. Data is not persisted across restarts.
"""

from datetime import datetime

from open_sre.storage.protocols import ChatMessage, ChatSession, ChatStore


class InMemoryChatStore(ChatStore):
    """In-memory implementation of ChatStore.
    
    Stores all data in dictionaries. Useful for testing and development.
    All data is lost when the process exits.
    """
    
    def __init__(self) -> None:
        """Initialize the in-memory store."""
        self._sessions: dict[str, ChatSession] = {}
    
    async def initialize(self) -> None:
        """No-op for in-memory store."""
        pass
    
    async def close(self) -> None:
        """Clear all data."""
        self._sessions.clear()
    
    async def get_session(self, session_id: str) -> ChatSession | None:
        """Get a session by ID, or None if not found."""
        return self._sessions.get(session_id)
    
    async def get_or_create_session(self, session_id: str) -> ChatSession:
        """Get a session by ID, creating it if not found."""
        if session_id not in self._sessions:
            self._sessions[session_id] = ChatSession(session_id=session_id)
        return self._sessions[session_id]
    
    async def add_message(self, session_id: str, message: ChatMessage) -> None:
        """Add a message to a session."""
        session = await self.get_or_create_session(session_id)
        session.add_message(message)
    
    async def add_messages(self, session_id: str, messages: list[ChatMessage]) -> None:
        """Add multiple messages to a session."""
        session = await self.get_or_create_session(session_id)
        for message in messages:
            session.add_message(message)
    
    async def get_messages(
        self, 
        session_id: str, 
        limit: int | None = None,
        before: datetime | None = None,
    ) -> list[ChatMessage]:
        """Get messages from a session."""
        session = self._sessions.get(session_id)
        if not session:
            return []
        
        messages = session.messages
        
        if before:
            messages = [m for m in messages if m.timestamp < before]
        
        if limit:
            messages = messages[-limit:]
        
        return messages
    
    async def delete_session(self, session_id: str) -> bool:
        """Delete a session and all its messages."""
        if session_id in self._sessions:
            del self._sessions[session_id]
            return True
        return False
    
    async def list_sessions(
        self, 
        limit: int = 100,
        offset: int = 0,
    ) -> list[ChatSession]:
        """List sessions ordered by last update time."""
        sessions = sorted(
            self._sessions.values(),
            key=lambda s: s.updated_at,
            reverse=True,
        )
        return sessions[offset:offset + limit]
