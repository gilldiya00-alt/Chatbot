
from database import SessionLocal
from models import Conversation, Message


def create_conversation(title="New Chat"):

    db = SessionLocal()

    try:
        conversation = Conversation(title=title)

        db.add(conversation)
        db.commit()
        db.refresh(conversation)

        return conversation.id

    finally:
        db.close()


def save_message(conversation_id, role, content):

    db = SessionLocal()

    try:
        message = Message(
            conversation_id=conversation_id,
            role=role,
            content=content
        )

        db.add(message)
        db.commit()

    finally:
        db.close()


def get_messages(conversation_id):

    db = SessionLocal()

    try:
        messages = (
            db.query(Message)
            .filter(
                Message.conversation_id == conversation_id
            )
            .order_by(Message.id.asc())
            .all()
        )

        return [
            {
                "role": message.role,
                "content": message.content
            }
            for message in messages
        ]

    finally:
        db.close()

