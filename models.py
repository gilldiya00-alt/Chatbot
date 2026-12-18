
from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    DateTime,
    ForeignKey,
    Float,
    func
)

from sqlalchemy.orm import relationship

from database import Base


# Conversation Model
class Conversation(Base):

    __tablename__ = "conversations"

    id = Column(Integer, primary_key=True, index=True)

    title = Column(String(255), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    messages = relationship(
        "Message",
        back_populates="conversation",
        cascade="all, delete-orphan"
    )

    token_usage = relationship(
        "TokenUsage",
        back_populates="conversation",
        cascade="all, delete-orphan"
    )


# Message Model
class Message(Base):

    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, index=True)

    conversation_id = Column(
        Integer,
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False
    )

    role = Column(String(20), nullable=False)

    content = Column(Text, nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    conversation = relationship(
        "Conversation",
        back_populates="messages"
    )


# Token Usage Model
class TokenUsage(Base):

    __tablename__ = "token_usage"

    id = Column(Integer, primary_key=True, index=True)

    conversation_id = Column(
        Integer,
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False
    )

    model = Column(String(100), nullable=False)

    prompt_tokens = Column(Integer, default=0)

    completion_tokens = Column(Integer, default=0)

    total_tokens = Column(Integer, default=0)

    estimated_cost = Column(Float, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    conversation = relationship(
        "Conversation",
        back_populates="token_usage"
    )


# Chatbot Settings Model
class ChatbotSettings(Base):

    __tablename__ = "chatbot_settings"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    temperature = Column(
        Float,
        nullable=False,
        default=0.7
    )

    system_prompt = Column(
        Text,
        nullable=False,
        default="You are a helpful AI assistant."
    )

    response_length = Column(
        String(20),
        nullable=False,
        default="medium"
    )

    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now()
    )
