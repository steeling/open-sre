"""Storage protocols for chat persistence.

Defines abstract interfaces for chat storage backends, allowing easy
swapping between SQLite, PostgreSQL, Redis, or other implementations.
"""

from abc import abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol, runtime_checkable
from uuid import UUID


@dataclass(frozen=True)
class ChatMessage:
    """A single message in a chat session.
    
    Attributes:
        role: Message role ("user", "assistant", "system", "tool")
        content: The message content
        timestamp: When the message was created
        tool_call_id: Optional tool call ID for tool responses
        metadata: Optional additional data (tool calls, etc.)
    """
    role: str
    content: str
    timestamp: datetime = field(default_factory=datetime.utcnow)
    tool_call_id: str | None = None
    metadata: dict | None = None
    
    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "role": self.role,
            "content": self.content,
            "timestamp": self.timestamp.isoformat(),
            "tool_call_id": self.tool_call_id,
            "metadata": self.metadata,
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "ChatMessage":
        """Create from dictionary."""
        return cls(
            role=data["role"],
            content=data["content"],
            timestamp=datetime.fromisoformat(data["timestamp"]) if data.get("timestamp") else datetime.utcnow(),
            tool_call_id=data.get("tool_call_id"),
            metadata=data.get("metadata"),
        )


@dataclass
class ChatSession:
    """A chat session containing message history.
    
    Attributes:
        session_id: Unique identifier for the session
        messages: List of messages in chronological order
        created_at: When the session was created
        updated_at: When the session was last updated
        metadata: Optional session-level metadata
    """
    session_id: str
    messages: list[ChatMessage] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    metadata: dict | None = None
    
    def add_message(self, message: ChatMessage) -> None:
        """Add a message to the session."""
        self.messages.append(message)
        self.updated_at = datetime.utcnow()


@runtime_checkable
class ChatStore(Protocol):
    """Abstract interface for chat storage backends.
    
    Implementations must provide async methods for session management.
    This allows swapping between SQLite, PostgreSQL, Redis, etc.
    
    Example:
        store = SQLiteChatStore("chat.db")
        await store.initialize()
        
        session = await store.get_or_create_session("session-123")
        await store.add_message("session-123", ChatMessage(role="user", content="hello"))
        
        history = await store.get_messages("session-123")
    """
    
    @abstractmethod
    async def initialize(self) -> None:
        """Initialize the storage backend (create tables, etc.)."""
        ...
    
    @abstractmethod
    async def close(self) -> None:
        """Close connections and cleanup resources."""
        ...
    
    @abstractmethod
    async def get_session(self, session_id: str) -> ChatSession | None:
        """Get a session by ID, or None if not found.
        
        Args:
            session_id: The session identifier
            
        Returns:
            ChatSession if found, None otherwise
        """
        ...
    
    @abstractmethod
    async def get_or_create_session(self, session_id: str) -> ChatSession:
        """Get a session by ID, creating it if not found.
        
        Args:
            session_id: The session identifier
            
        Returns:
            ChatSession (existing or newly created)
        """
        ...
    
    @abstractmethod
    async def add_message(self, session_id: str, message: ChatMessage) -> None:
        """Add a message to a session.
        
        Creates the session if it doesn't exist.
        
        Args:
            session_id: The session identifier
            message: The message to add
        """
        ...
    
    @abstractmethod
    async def add_messages(self, session_id: str, messages: list[ChatMessage]) -> None:
        """Add multiple messages to a session.
        
        Creates the session if it doesn't exist.
        
        Args:
            session_id: The session identifier
            messages: The messages to add
        """
        ...
    
    @abstractmethod
    async def get_messages(
        self, 
        session_id: str, 
        limit: int | None = None,
        before: datetime | None = None,
    ) -> list[ChatMessage]:
        """Get messages from a session.
        
        Args:
            session_id: The session identifier
            limit: Maximum number of messages to return (most recent)
            before: Only return messages before this timestamp
            
        Returns:
            List of messages in chronological order
        """
        ...
    
    @abstractmethod
    async def delete_session(self, session_id: str) -> bool:
        """Delete a session and all its messages.
        
        Args:
            session_id: The session identifier
            
        Returns:
            True if deleted, False if not found
        """
        ...
    
    @abstractmethod
    async def list_sessions(
        self, 
        limit: int = 100,
        offset: int = 0,
    ) -> list[ChatSession]:
        """List sessions ordered by last update time.
        
        Args:
            limit: Maximum number of sessions to return
            offset: Number of sessions to skip
            
        Returns:
            List of sessions (without full message history)
        """
        ...
