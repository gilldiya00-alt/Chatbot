
from database import SessionLocal

from models import (
    Conversation,
    Message,
    TokenUsage
)

from sqlalchemy import func
from models import Conversation, Message


# 1. Create a new conversation
def create_conversation(title="New Chat"):

    db = SessionLocal()

    try:
        conversation = Conversation(
            title=title
        )

        db.add(conversation)
        db.commit()
        db.refresh(conversation)

        return conversation.id

    finally:
        db.close()


# 2. Save user or AI message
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


# 3. Get all messages of a conversation
def get_messages(conversation_id):

    db = SessionLocal()

    try:
        messages = (
            db.query(Message)
            .filter(
                Message.conversation_id == conversation_id
            )
            .order_by(Message.id)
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


# 4. Get all conversations
def get_all_conversations():

    db = SessionLocal()

    try:
        conversations = (
            db.query(Conversation)
            .order_by(Conversation.id.desc())
            .all()
        )

        return [
            {
                "id": conversation.id,
                "title": conversation.title,
                "created_at": conversation.created_at
            }
            for conversation in conversations
        ]

    finally:
        db.close()


# 5. Check whether a conversation exists
def get_conversation(conversation_id):

    db = SessionLocal()

    try:
        conversation = (
            db.query(Conversation)
            .filter(
                Conversation.id == conversation_id
            )
            .first()
        )

        return conversation is not None

    finally:
        db.close()


# 6. Update conversation title
def update_conversation_title(conversation_id, title):

    db = SessionLocal()

    try:
        conversation = (
            db.query(Conversation)
            .filter(
                Conversation.id == conversation_id
            )
            .first()
        )

        if conversation:

            conversation.title = title
            db.commit()

    finally:
        db.close()


# 7. Save token usage
def save_token_usage(
    conversation_id,
    model,
    prompt_tokens,
    completion_tokens,
    total_tokens
):

    db = SessionLocal()

    try:
        usage = TokenUsage(
            conversation_id=conversation_id,
            model=model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens
        )

        db.add(usage)
        db.commit()

    finally:
        db.close()


# 8. Get token usage summary
def get_usage_summary(conversation_id):

    db = SessionLocal()

    try:
        records = (
            db.query(TokenUsage)
            .filter(
                TokenUsage.conversation_id == conversation_id
            )
            .all()
        )

        return {
            "prompt_tokens": sum(
                item.prompt_tokens or 0
                for item in records
            ),

            "completion_tokens": sum(
                item.completion_tokens or 0
                for item in records
            ),

            "total_tokens": sum(
                item.total_tokens or 0
                for item in records
            )
        }

    finally:
        db.close()




def delete_conversation(conversation_id):
    db = SessionLocal()

    try:
        conversation = db.get(Conversation, conversation_id)

        if not conversation:
            return False

        db.delete(conversation)
        db.commit()

        return True

    except Exception as e:
        db.rollback()
        print(f"Error deleting conversation: {e}")
        return False

    finally:
        db.close()





def search_conversations(keyword):
    db = SessionLocal()

    try:
        conversations = (
            db.query(Conversation)
            .filter(Conversation.title.ilike(f"%{keyword}%"))
            .order_by(Conversation.id.desc())
            .all()
        )

        return [
            {
                "id": conversation.id,
                "title": conversation.title,
                "created_at": conversation.created_at
            }
            for conversation in conversations
        ]

    except Exception as e:
        print(f"Error searching conversations: {e}")
        return []

    finally:
        db.close()




def rename_conversation(conversation_id, new_title):
    db = SessionLocal()

    try:
        conversation = db.get(Conversation, conversation_id)

        if not conversation:
            return False

        conversation.title = new_title

        db.commit()

        return True

    except Exception as e:
        db.rollback()
        print(f"Error renaming conversation: {e}")
        return False

    finally:
        db.close()




def get_conversation_statistics():
    db = SessionLocal()

    try:
        # Total conversations
        total_conversations = db.query(
            func.count(Conversation.id)
        ).scalar() or 0

        # Total messages
        total_messages = db.query(
            func.count(Message.id)
        ).scalar() or 0

        # Total user messages
        user_messages = db.query(
            func.count(Message.id)
        ).filter(
            Message.role == "user"
        ).scalar() or 0

        # Total AI responses
        ai_responses = db.query(
            func.count(Message.id)
        ).filter(
            Message.role == "assistant"
        ).scalar() or 0

        # Most active conversation
        most_active = (
            db.query(
                Conversation.id,
                Conversation.title,
                func.count(Message.id).label("message_count")
            )
            .join(Message)
            .group_by(
                Conversation.id,
                Conversation.title
            )
            .order_by(
                func.count(Message.id).desc()
            )
            .first()
        )

        if most_active:
            most_active_conversation = {
                "id": most_active.id,
                "title": most_active.title,
                "message_count": most_active.message_count
            }
        else:
            most_active_conversation = None

        return {
            "total_conversations": total_conversations,
            "total_messages": total_messages,
            "user_messages": user_messages,
            "ai_responses": ai_responses,
            "most_active_conversation": most_active_conversation
        }

    except Exception as e:
        print(f"Error getting statistics: {e}")
        return None

    finally:
        db.close()



def clear_all_conversations():
    db = SessionLocal()

    try:
        conversations = db.query(Conversation).all()

        deleted_count = len(conversations)

        for conversation in conversations:
            db.delete(conversation)

        db.commit()

        return deleted_count

    except Exception as e:
        db.rollback()
        print(f"Error clearing conversations: {e}")
        return None

    finally:
        db.close()


# ==========================================
# GET MESSAGES WITH DATABASE IDS
# ==========================================

def get_messages_with_ids(conversation_id):

    db = SessionLocal()

    try:
        messages = (
            db.query(Message)
            .filter(Message.conversation_id == conversation_id)
            .order_by(Message.id.asc())
            .all()
        )

        return [
            {
                "id": message.id,
                "role": message.role,
                "content": message.content
            }
            for message in messages
        ]

    except Exception as e:
        print(f"Error getting messages: {e}")
        return []

    finally:
        db.close()


# ==========================================
# EDIT MESSAGE AND REMOVE LATER MESSAGES
# ==========================================

def edit_message(conversation_id, message_id, new_content):

    db = SessionLocal()

    try:
        message = (
            db.query(Message)
            .filter(
                Message.id == message_id,
                Message.conversation_id == conversation_id
            )
            .first()
        )

        if not message or message.role != "user":
            return False

        # Find all messages after the selected message.
        later_messages = (
            db.query(Message)
            .filter(
                Message.conversation_id == conversation_id,
                Message.id > message_id
            )
            .all()
        )

        # Delete outdated messages.
        for later_message in later_messages:
            db.delete(later_message)

        # Update the selected user message.
        message.content = new_content

        db.commit()

        return True

    except Exception as e:
        db.rollback()
        print(f"Error editing message: {e}")
        return False

    finally:
        db.close()



def replace_assistant_response(conversation_id, message_id, new_content):
    db = SessionLocal()

    try:
        # Find the selected AI response
        message = (
            db.query(Message)
            .filter(
                Message.id == message_id,
                Message.conversation_id == conversation_id
            )
            .first()
        )

        # Only assistant messages can be regenerated
        if not message or message.role != "assistant":
            return False

        # Remove the selected response and all later messages
        later_messages = (
            db.query(Message)
            .filter(
                Message.conversation_id == conversation_id,
                Message.id >= message_id
            )
            .all()
        )

        for old_message in later_messages:
            db.delete(old_message)

        # Save the newly generated response
        new_message = Message(
            conversation_id=conversation_id,
            role="assistant",
            content=new_content
        )

        db.add(new_message)
        db.commit()

        return True

    except Exception as e:
        db.rollback()
        print(f"Error replacing AI response: {e}")
        return False

    finally:
        db.close()