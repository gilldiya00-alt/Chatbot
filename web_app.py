
import json
import re
import time
from pathlib import Path

from groq import Groq

from fastapi import (
    FastAPI,
    HTTPException,
    UploadFile,
    File,
    Request,
)

from fastapi.responses import (
    FileResponse,
    StreamingResponse,
    PlainTextResponse,
    JSONResponse,
)

from fastapi.staticfiles import StaticFiles

from pydantic import BaseModel, Field, field_validator

# ==================================================
# CONFIGURATION IMPORT
# ==================================================

from config import (
    GROQ_API_KEY as API_KEY,
    GROQ_MODEL as MODEL,
    AVAILABLE_MODELS,
    TEMPERATURE,
    MAX_TOKENS,
    MAX_MESSAGE_LENGTH,
    CHATBOT_SYSTEM_PROMPT as SYSTEM_PROMPT,
)

# ==================================================
# DATABASE IMPORTS
# ==================================================

from database import init_db, SessionLocal
from models import Message, ChatbotSettings

# POSTGRESQL BACKUP AND RESTORE
from backup_service import (
    create_database_backup,
    restore_database_backup,
    BACKUP_DIR,
)

from chat_service import (
    create_conversation,
    save_message,
    get_messages,
    get_all_conversations,
    get_conversation,
    update_conversation_title,
    save_token_usage,
    get_usage_summary,
    delete_conversation,
    search_conversations,
    rename_conversation,
    get_conversation_statistics,
    clear_all_conversations,
    get_messages_with_ids,
    edit_message,
)

# ==================================================
# RETRY HANDLER
# ==================================================

from retry_handler import (
    retry_call,
    is_retryable_error,
    MAX_RETRIES,
)

# ==================================================
# LOGGER
# ==================================================

from logger_config import logger

# ==================================================
# VALIDATORS
# ==================================================

from validators import (
    validate_message,
    validate_title,
    validate_file_size,
)

# ==================================================
# CONFIGURATION
# ==================================================

client = Groq(api_key=API_KEY)

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR / "frontend"

MAX_BACKUP_SIZE = 2 * 1024 * 1024
BACKUP_VERSION = 1

app = FastAPI(
    title="Basic AI Chatbot API",
    version="1.0.0",
)

app.mount(
    "/static",
    StaticFiles(directory=str(FRONTEND_DIR)),
    name="static",
)


# ==================================================
# STARTUP
# ==================================================

@app.on_event("startup")
def startup_event():
    try:
        init_db()

        logger.info("Chatbot application started successfully.")
        logger.info("Using AI model: %s", MODEL)

    except Exception:
        logger.exception("Application startup failed.")
        raise


# ==================================================
# GLOBAL ERROR HANDLER
# ==================================================

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception(
        "Unexpected error on %s %s",
        request.method,
        request.url.path,
    )

    return JSONResponse(
        status_code=500,
        content={
            "detail": "An unexpected server error occurred."
        },
    )


# ==================================================
# INPUT VALIDATION MODELS
# ==================================================

class ConversationCreate(BaseModel):
    title: str = Field(
        default="New Chat",
        max_length=255,
    )

    @field_validator("title")
    @classmethod
    def check_title(cls, value):
        return validate_title(value)


class RenameRequest(BaseModel):
    title: str = Field(
        min_length=1,
        max_length=255,
    )

    @field_validator("title")
    @classmethod
    def check_title(cls, value):
        return validate_title(value)


class MessageRequest(BaseModel):
    content: str = Field(
        min_length=1,
        max_length=MAX_MESSAGE_LENGTH,
    )

    model: str | None = None

    @field_validator("content")
    @classmethod
    def check_message(cls, value):
        return validate_message(value)


class EditRequest(BaseModel):
    message_id: int = Field(gt=0)

    content: str = Field(
        min_length=1,
        max_length=MAX_MESSAGE_LENGTH,
    )

    @field_validator("content")
    @classmethod
    def check_message(cls, value):
        return validate_message(value)


class RegenerateRequest(BaseModel):
    message_id: int = Field(gt=0)


# ==================================================
# SETTINGS VALIDATION MODEL
# ==================================================

class SettingsUpdate(BaseModel):

    temperature: float = Field(
        ge=0.0,
        le=2.0
    )

    system_prompt: str = Field(
        min_length=1,
        max_length=5000
    )

    response_length: str = Field(
        pattern="^(short|medium|long)$"
    )


# ==================================================
# DATABASE RESTORE REQUEST MODEL
# ==================================================

class DatabaseRestoreRequest(BaseModel):

    filename: str = Field(
        min_length=1,
        max_length=255
    )

    confirm_restore: bool = Field(
        default=False
    )


# ==================================================
# HELPER FUNCTIONS
# ==================================================

def require_conversation(conversation_id: int):
    conversation = get_conversation(conversation_id)

    if not conversation:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found",
        )

    return conversation


def ai_messages(history, system_prompt=None):
    """Build the AI message list using the currently saved system prompt."""
    return [
        {
            "role": "system",
            "content": system_prompt or SYSTEM_PROMPT,
        },
        *history,
    ]


def get_ai_settings():
    """Load the saved chatbot settings for one AI request."""
    db = SessionLocal()

    try:
        settings = get_or_create_settings(db)

        return {
            "temperature": settings.temperature,
            "system_prompt": settings.system_prompt,
            "response_length": settings.response_length,
        }

    except Exception:
        db.rollback()
        logger.exception("Could not load settings for AI response.")
        raise HTTPException(
            status_code=500,
            detail="Could not load chatbot settings.",
        )

    finally:
        db.close()


def get_response_max_tokens(response_length):
    """Apply the selected response length without exceeding MAX_TOKENS."""
    limits = {
        "short": min(512, MAX_TOKENS),
        "medium": min(1024, MAX_TOKENS),
        "long": MAX_TOKENS,
    }
    return limits.get(response_length, min(1024, MAX_TOKENS))


def save_usage_if_available(conversation_id, usage, model=MODEL):
    if usage is None:
        return

    try:
        save_token_usage(
            conversation_id=conversation_id,
            model=model,
            prompt_tokens=usage.prompt_tokens or 0,
            completion_tokens=usage.completion_tokens or 0,
            total_tokens=usage.total_tokens or 0,
        )

        logger.info(
            "Token usage saved for conversation %s",
            conversation_id,
        )

    except Exception:
        logger.exception(
            "Could not save token usage for conversation %s",
            conversation_id,
        )


def generate_title(text):
    try:
        result = retry_call(
            client.chat.completions.create,
            model=MODEL,
            messages=[
                {
                    "role": "system",
                    "content": "Create a short title in 3 to 6 words.",
                },
                {
                    "role": "user",
                    "content": text,
                },
            ],
            max_tokens=30,
            temperature=0.5,
        )

        title = result.choices[0].message.content

        if title:
            return title.strip().strip('"')[:255]

        return text[:45] or "New Chat"

    except Exception:
        logger.exception("Conversation title generation failed.")
        return text[:45] or "New Chat"


def get_conversation_field(conversation, field, default=None):
    """
    Supports both dictionary and SQLAlchemy-style conversation objects.
    """

    if isinstance(conversation, dict):
        return conversation.get(field, default)

    return getattr(conversation, field, default)


def validate_backup_data(data):
    """
    Validate the JSON backup before saving anything to the database.
    """

    if not isinstance(data, dict):
        raise ValueError("Backup must contain a JSON object.")

    if data.get("backup_version") != BACKUP_VERSION:
        raise ValueError("Unsupported backup version.")

    conversations = data.get("conversations")

    if not isinstance(conversations, list):
        raise ValueError("Backup conversations must be a list.")

    if len(conversations) > 500:
        raise ValueError("Backup contains too many conversations.")

    validated_conversations = []
    total_messages = 0

    for conversation in conversations:

        if not isinstance(conversation, dict):
            raise ValueError("Invalid conversation in backup.")

        title = conversation.get("title")

        if not isinstance(title, str) or not title.strip():
            raise ValueError("Every conversation must have a title.")

        title = title.strip()

        if len(title) > 255:
            raise ValueError("A conversation title is too long.")

        messages = conversation.get("messages")

        if not isinstance(messages, list):
            raise ValueError("Conversation messages must be a list.")

        total_messages += len(messages)

        if total_messages > 10000:
            raise ValueError("Backup contains too many messages.")

        validated_messages = []

        for message in messages:

            if not isinstance(message, dict):
                raise ValueError("Invalid message in backup.")

            role = message.get("role")
            content = message.get("content")

            if role not in ("user", "assistant"):
                raise ValueError("Message role must be user or assistant.")

            if not isinstance(content, str) or not content.strip():
                raise ValueError("Message content cannot be empty.")

            if len(content) > MAX_MESSAGE_LENGTH:
                raise ValueError("A message exceeds the allowed length.")

            validated_messages.append({
                "role": role,
                "content": content,
            })

        validated_conversations.append({
            "title": title,
            "messages": validated_messages,
        })

    return validated_conversations


# ==================================================
# FRONTEND ROUTES
# ==================================================

@app.get("/")
def home():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "model": MODEL,
    }


# ==================================================
# POSTGRESQL DATABASE BACKUP API
# ==================================================

@app.post("/api/backup/database")
def database_backup():

    try:
        result = create_database_backup()

        logger.info(
            "PostgreSQL database backup created: %s",
            result["filename"],
        )

        return {
            "success": True,
            "message": result["message"],
            "filename": result["filename"],
            "size_bytes": result["size_bytes"],
        }

    except Exception:
        logger.exception("PostgreSQL database backup failed.")

        raise HTTPException(
            status_code=500,
            detail="Could not create database backup. Check server logs.",
        )


# ==================================================
# LIST POSTGRESQL DATABASE BACKUPS API
# ==================================================

@app.get("/api/backup/database/list")
def list_database_backups():

    try:
        backups = []

        backup_files = sorted(
            BACKUP_DIR.glob("*.dump"),
            key=lambda file: file.stat().st_mtime,
            reverse=True,
        )

        for backup_file in backup_files:

            if not backup_file.is_file():
                continue

            file_stats = backup_file.stat()

            backups.append({
                "filename": backup_file.name,
                "size_bytes": file_stats.st_size,
                "modified_at": time.strftime(
                    "%Y-%m-%d %H:%M:%S",
                    time.localtime(file_stats.st_mtime),
                ),
            })

        logger.info(
            "Database backup list requested. Files found: %s",
            len(backups),
        )

        return {
            "success": True,
            "total_backups": len(backups),
            "backups": backups,
        }

    except Exception:
        logger.exception(
            "Could not retrieve database backup list."
        )

        raise HTTPException(
            status_code=500,
            detail="Could not retrieve database backups.",
        )


# ==================================================
# POSTGRESQL DATABASE RESTORE API
# ==================================================

@app.post("/api/backup/database/restore")
def restore_database(data: DatabaseRestoreRequest):

    if data.confirm_restore is not True:
        raise HTTPException(
            status_code=400,
            detail=(
                "Database restore was not confirmed. "
                "Set confirm_restore to true to continue."
            ),
        )

    try:
        result = restore_database_backup(
            filename=data.filename,
            confirm_restore=data.confirm_restore,
        )

        logger.warning(
            "PostgreSQL database restore completed. "
            "Backup: %s, Database: %s",
            result["filename"],
            result["database"],
        )

        return {
            "success": True,
            "message": result["message"],
            "filename": result["filename"],
            "database": result["database"],
            "size_bytes": result["size_bytes"],
        }

    except FileNotFoundError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except Exception:
        logger.exception("PostgreSQL database restoration failed.")

        raise HTTPException(
            status_code=500,
            detail="Database restoration failed. Check server logs.",
        )


# ==================================================
# CHATBOT SETTINGS
# ==================================================

def get_or_create_settings(db):

    settings = (
        db.query(ChatbotSettings)
        .filter(ChatbotSettings.id == 1)
        .first()
    )

    if not settings:

        settings = ChatbotSettings(
            id=1,
            temperature=0.7,
            system_prompt="You are a helpful AI assistant.",
            response_length="medium"
        )

        db.add(settings)
        db.commit()
        db.refresh(settings)

    return settings


@app.get("/api/settings")
def get_settings():

    db = SessionLocal()

    try:

        settings = get_or_create_settings(db)

        return {
            "temperature": settings.temperature,
            "system_prompt": settings.system_prompt,
            "response_length": settings.response_length,
            "updated_at": settings.updated_at
        }

    except Exception:

        db.rollback()
        logger.exception("Could not retrieve chatbot settings.")

        raise HTTPException(
            status_code=500,
            detail="Could not retrieve chatbot settings."
        )

    finally:
        db.close()


@app.put("/api/settings")
def update_settings(data: SettingsUpdate):

    db = SessionLocal()

    try:

        settings = get_or_create_settings(db)

        settings.temperature = data.temperature
        settings.system_prompt = data.system_prompt
        settings.response_length = data.response_length

        db.commit()
        db.refresh(settings)

        logger.info("Chatbot settings updated successfully.")

        return {
            "message": "Settings updated successfully.",
            "temperature": settings.temperature,
            "system_prompt": settings.system_prompt,
            "response_length": settings.response_length,
            "updated_at": settings.updated_at
        }

    except Exception:

        db.rollback()
        logger.exception("Could not update chatbot settings.")

        raise HTTPException(
            status_code=500,
            detail="Could not update chatbot settings."
        )

    finally:
        db.close()


@app.post("/api/settings/reset")
def reset_settings():

    db = SessionLocal()

    try:

        settings = get_or_create_settings(db)

        settings.temperature = 0.7
        settings.system_prompt = "You are a helpful AI assistant."
        settings.response_length = "medium"

        db.commit()
        db.refresh(settings)

        logger.info("Chatbot settings reset to defaults.")

        return {
            "message": "Settings reset successfully.",
            "temperature": settings.temperature,
            "system_prompt": settings.system_prompt,
            "response_length": settings.response_length
        }

    except Exception:

        db.rollback()
        logger.exception("Could not reset chatbot settings.")

        raise HTTPException(
            status_code=500,
            detail="Could not reset chatbot settings."
        )

    finally:
        db.close()


# ==================================================
# AVAILABLE AI MODELS
# ==================================================

@app.get("/api/models")
def get_available_models():
    return {
        "default_model": MODEL,
        "available_models": AVAILABLE_MODELS,
    }


# ==================================================
# CONVERSATION ROUTES
# ==================================================

@app.get("/api/conversations")
def list_conversations():
    return get_all_conversations()


@app.post("/api/conversations")
def new_conversation(data: ConversationCreate):
    try:
        title = data.title

        conversation_id = create_conversation(title)

        logger.info(
            "New conversation created. ID: %s",
            conversation_id,
        )

        return {
            "id": conversation_id,
            "title": title,
        }

    except Exception:
        logger.exception("Could not create conversation.")

        raise HTTPException(
            status_code=500,
            detail="Could not create conversation.",
        )


@app.get("/api/conversations/{conversation_id}")
def conversation_detail(conversation_id: int):
    require_conversation(conversation_id)

    return {
        "id": conversation_id,
        "messages": get_messages_with_ids(conversation_id),
    }


@app.delete("/api/conversations/{conversation_id}")
def remove_conversation(conversation_id: int):
    require_conversation(conversation_id)

    if not delete_conversation(conversation_id):
        raise HTTPException(
            status_code=500,
            detail="Could not delete conversation.",
        )

    logger.info(
        "Conversation deleted. ID: %s",
        conversation_id,
    )

    return {
        "message": "Conversation deleted",
    }


@app.patch("/api/conversations/{conversation_id}")
def update_title(conversation_id: int, data: RenameRequest):
    require_conversation(conversation_id)

    if not rename_conversation(conversation_id, data.title):
        raise HTTPException(
            status_code=400,
            detail="Could not rename conversation.",
        )

    logger.info(
        "Conversation %s renamed.",
        conversation_id,
    )

    return {
        "message": "Conversation renamed",
        "title": data.title,
    }


# ==================================================
# SEARCH
# ==================================================

@app.get("/api/search")
def search(q: str = ""):
    if len(q) > 255:
        raise HTTPException(
            status_code=422,
            detail="Search query cannot exceed 255 characters.",
        )

    if not q.strip():
        return []

    return search_conversations(q.strip())


# ==================================================
# STATISTICS
# ==================================================

@app.get("/api/statistics")
def statistics():
    return get_conversation_statistics()


# ==================================================
# TOKEN USAGE
# ==================================================

@app.get("/api/conversations/{conversation_id}/usage")
def token_usage(conversation_id: int):
    require_conversation(conversation_id)

    return get_usage_summary(conversation_id) or {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
    }


# ==================================================
# SEND MESSAGE WITH STREAMING
# ==================================================

@app.post("/api/conversations/{conversation_id}/messages")
def send_message(conversation_id: int, data: MessageRequest):
    require_conversation(conversation_id)

    content = data.content
    selected_model = data.model or MODEL

    if selected_model not in AVAILABLE_MODELS:
        raise HTTPException(
            status_code=400,
            detail="Selected AI model is not available.",
        )

    previous = get_messages(conversation_id)

    if not previous:
        update_conversation_title(
            conversation_id,
            generate_title(content),
        )

    save_message(
        conversation_id,
        "user",
        content,
    )

    logger.info(
        "User message saved in conversation %s",
        conversation_id,
    )

    history = get_messages(conversation_id)
    ai_settings = get_ai_settings()
    response_max_tokens = get_response_max_tokens(
        ai_settings["response_length"]
    )

    def event_stream():
        full_response = ""
        usage = None

        for attempt in range(MAX_RETRIES):

            try:
                stream = client.chat.completions.create(
                    model=selected_model,
                    messages=ai_messages(
                        history,
                        ai_settings["system_prompt"],
                    ),
                    temperature=ai_settings["temperature"],
                    max_tokens=response_max_tokens,
                    stream=True,
                )

                for chunk in stream:

                    if getattr(chunk, "usage", None) is not None:
                        usage = chunk.usage

                    if not chunk.choices:
                        continue

                    token = chunk.choices[0].delta.content

                    if token:
                        full_response += token

                        yield (
                            f"data: {json.dumps({'token': token})}\n\n"
                        )

                save_message(
                    conversation_id,
                    "assistant",
                    full_response,
                )

                save_usage_if_available(
                    conversation_id,
                    usage,
                    selected_model,
                )

                logger.info(
                    "AI response completed for conversation %s",
                    conversation_id,
                )

                yield (
                    f"data: {json.dumps({'done': True, 'message': full_response})}\n\n"
                )

                return

            except Exception as exc:

                if full_response:
                    logger.exception(
                        "Streaming failed after partial response."
                    )

                    yield (
                        f"data: {json.dumps({'error': 'AI response was interrupted.'})}\n\n"
                    )

                    return

                if (
                    not is_retryable_error(exc)
                    or attempt == MAX_RETRIES - 1
                ):
                    logger.exception(
                        "AI streaming request failed."
                    )

                    yield (
                        f"data: {json.dumps({'error': 'AI service is temporarily unavailable. Please try again.'})}\n\n"
                    )

                    return

                wait_time = 2 ** attempt

                logger.warning(
                    "Streaming request failed. Retrying in %s seconds. Attempt %s/%s",
                    wait_time,
                    attempt + 2,
                    MAX_RETRIES,
                )

                time.sleep(wait_time)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
    )


# ==================================================
# EDIT MESSAGE
# ==================================================

@app.post("/api/conversations/{conversation_id}/edit")
def edit_user_message(conversation_id: int, data: EditRequest):
    require_conversation(conversation_id)

    try:
        changed = edit_message(
            conversation_id,
            data.message_id,
            data.content,
        )

        if not changed:
            raise HTTPException(
                status_code=400,
                detail="Could not edit this user message.",
            )

        history = get_messages(conversation_id)
        ai_settings = get_ai_settings()
        response_max_tokens = get_response_max_tokens(
            ai_settings["response_length"]
        )

        result = retry_call(
            client.chat.completions.create,
            model=MODEL,
            messages=ai_messages(
                history,
                ai_settings["system_prompt"],
            ),
            temperature=ai_settings["temperature"],
            max_tokens=response_max_tokens,
        )

        answer = result.choices[0].message.content or ""

        save_message(
            conversation_id,
            "assistant",
            answer,
        )

        save_usage_if_available(
            conversation_id,
            getattr(result, "usage", None),
        )

        logger.info(
            "Message edited in conversation %s",
            conversation_id,
        )

        return {
            "response": answer,
            "messages": get_messages_with_ids(conversation_id),
        }

    except HTTPException:
        raise

    except Exception:
        logger.exception("Message editing failed.")

        raise HTTPException(
            status_code=502,
            detail="Message was edited, but the AI response failed. Please try again.",
        )


# ==================================================
# REGENERATE AI RESPONSE
# ==================================================

@app.post("/api/conversations/{conversation_id}/regenerate")
def regenerate_answer(conversation_id: int, data: RegenerateRequest):
    require_conversation(conversation_id)

    db = SessionLocal()

    try:
        rows = (
            db.query(Message)
            .filter(
                Message.conversation_id == conversation_id
            )
            .order_by(Message.id.asc())
            .all()
        )

        selected_index = next(
            (
                i
                for i, row in enumerate(rows)
                if row.id == data.message_id
                and row.role == "assistant"
            ),
            None,
        )

        if selected_index is None:
            raise HTTPException(
                status_code=404,
                detail="AI response not found.",
            )

        history = [
            {
                "role": row.role,
                "content": row.content,
            }
            for row in rows[:selected_index]
        ]

        ai_settings = get_ai_settings()
        response_max_tokens = get_response_max_tokens(
            ai_settings["response_length"]
        )

        result = retry_call(
            client.chat.completions.create,
            model=MODEL,
            messages=ai_messages(
                history,
                ai_settings["system_prompt"],
            ),
            temperature=ai_settings["temperature"],
            max_tokens=response_max_tokens,
        )

        answer = result.choices[0].message.content or ""

        usage = getattr(result, "usage", None)

        for row in rows[selected_index:]:
            db.delete(row)

        db.add(
            Message(
                conversation_id=conversation_id,
                role="assistant",
                content=answer,
            )
        )

        db.commit()

        save_usage_if_available(
            conversation_id,
            usage,
        )

        logger.info(
            "AI response regenerated for conversation %s",
            conversation_id,
        )

        return {
            "response": answer,
            "messages": get_messages_with_ids(conversation_id),
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()

        logger.exception(
            "Could not regenerate AI response."
        )

        raise HTTPException(
            status_code=502,
            detail="Could not regenerate AI response. Please try again.",
        )

    finally:
        db.close()


# ==================================================
# EXPORT ONE CONVERSATION AS TXT
# ==================================================

@app.get("/api/conversations/{conversation_id}/export")
def export_chat(conversation_id: int):
    require_conversation(conversation_id)

    messages = get_messages(conversation_id)

    parts = [
        f"Conversation ID: {conversation_id}",
        "=" * 50,
        "",
    ]

    for message in messages:
        parts.extend([
            message["role"].upper() + ":",
            message["content"],
            "",
        ])

    logger.info(
        "Conversation exported as TXT. ID: %s",
        conversation_id,
    )

    return PlainTextResponse(
        "\n".join(parts),
        headers={
            "Content-Disposition": (
                f'attachment; filename="conversation_{conversation_id}.txt"'
            )
        },
    )


# ==================================================
# EXPORT ALL CONVERSATIONS AS JSON
# ==================================================

@app.get("/api/backup/export")
def export_backup():
    try:
        conversations = get_all_conversations()

        backup_conversations = []

        for conversation in conversations:

            conversation_id = get_conversation_field(
                conversation,
                "id",
            )

            title = get_conversation_field(
                conversation,
                "title",
                "Untitled Chat",
            )

            if conversation_id is None:
                continue

            messages = get_messages(conversation_id)

            backup_conversations.append({
                "title": title,
                "messages": [
                    {
                        "role": message["role"],
                        "content": message["content"],
                    }
                    for message in messages
                ],
            })

        backup_data = {
            "backup_version": BACKUP_VERSION,
            "application": "Basic AI Chatbot",
            "conversations": backup_conversations,
        }

        logger.info(
            "JSON backup created. Conversations: %s",
            len(backup_conversations),
        )

        return JSONResponse(
            content=backup_data,
            headers={
                "Content-Disposition": (
                    'attachment; filename="chatbot_backup.json"'
                )
            },
        )

    except Exception:
        logger.exception("Could not export JSON backup.")

        raise HTTPException(
            status_code=500,
            detail="Could not create backup.",
        )


# ==================================================
# IMPORT AND RESTORE JSON BACKUP
# ==================================================

@app.post("/api/backup/import")
async def import_backup(file: UploadFile = File(...)):

    if (
        not file.filename
        or not file.filename.lower().endswith(".json")
    ):
        raise HTTPException(
            status_code=400,
            detail="Please upload a JSON backup file.",
        )

    try:
        file_content = await file.read(
            MAX_BACKUP_SIZE + 1
        )

        validate_file_size(len(file_content))

        if len(file_content) > MAX_BACKUP_SIZE:
            raise HTTPException(
                status_code=413,
                detail="Backup file cannot exceed 2 MB.",
            )

    except ValueError as exc:
        raise HTTPException(
            status_code=413,
            detail=str(exc),
        )

    finally:
        await file.close()

    try:
        backup_data = json.loads(
            file_content.decode("utf-8")
        )

        conversations = validate_backup_data(
            backup_data
        )

    except json.JSONDecodeError:
        raise HTTPException(
            status_code=400,
            detail="Invalid JSON file.",
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )

    imported_ids = []

    try:
        for conversation in conversations:

            conversation_id = create_conversation(
                conversation["title"]
            )

            imported_ids.append(conversation_id)

            for message in conversation["messages"]:
                save_message(
                    conversation_id,
                    message["role"],
                    message["content"],
                )

        logger.info(
            "JSON backup restored. Conversations: %s",
            len(imported_ids),
        )

        return {
            "message": "Backup restored successfully.",
            "imported_conversations": len(imported_ids),
            "imported_messages": sum(
                len(conversation["messages"])
                for conversation in conversations
            ),
            "conversation_ids": imported_ids,
        }

    except Exception:
        logger.exception("JSON backup restoration failed.")

        for conversation_id in imported_ids:
            try:
                delete_conversation(conversation_id)
            except Exception:
                logger.exception(
                    "Could not clean up imported conversation %s",
                    conversation_id,
                )

        raise HTTPException(
            status_code=500,
            detail="Could not restore backup. Please check the server logs.",
        )


# ==================================================
# IMPORT ONE CONVERSATION FROM TXT
# ==================================================

@app.post("/api/import")
async def import_chat(file: UploadFile = File(...)):

    if (
        not file.filename
        or not file.filename.lower().endswith(".txt")
    ):
        raise HTTPException(
            status_code=400,
            detail="Please upload a TXT file.",
        )

    try:
        file_content = await file.read(
            2 * 1024 * 1024 + 1
        )

        validate_file_size(len(file_content))

    except ValueError as exc:
        raise HTTPException(
            status_code=413,
            detail=str(exc),
        )

    finally:
        await file.close()

    text_content = file_content.decode(
        "utf-8",
        errors="replace",
    )

    matches = list(
        re.finditer(
            r"(?m)^(USER|ASSISTANT):[ \t]*$",
            text_content,
        )
    )

    if not matches:
        raise HTTPException(
            status_code=400,
            detail="No valid USER/ASSISTANT messages found.",
        )

    imported = []

    for i, match in enumerate(matches):

        end = (
            matches[i + 1].start()
            if i + 1 < len(matches)
            else len(text_content)
        )

        body = text_content[match.end():end].strip()

        if body:
            imported.append(
                (match.group(1).lower(), body)
            )

    if not imported:
        raise HTTPException(
            status_code=400,
            detail="The uploaded file contains no messages.",
        )

    title = Path(file.filename).stem[:255].strip()

    if not title:
        title = "Imported Chat"

    conversation_id = create_conversation(title)

    try:
        for role, body in imported:
            save_message(
                conversation_id,
                role,
                body,
            )

    except Exception:
        logger.exception("Conversation import failed.")

        delete_conversation(conversation_id)

        raise HTTPException(
            status_code=500,
            detail="Could not import conversation.",
        )

    logger.info(
        "TXT conversation imported. ID: %s",
        conversation_id,
    )

    return {
        "id": conversation_id,
        "title": title,
        "imported_messages": len(imported),
    }


# ==================================================
# CLEAR ALL CONVERSATIONS
# ==================================================

@app.delete("/api/conversations")
def clear_conversations():

    try:
        count = clear_all_conversations()

        if count is None:
            raise HTTPException(
                status_code=500,
                detail="Could not clear conversations.",
            )

        logger.warning(
            "All conversations cleared. Deleted count: %s",
            count,
        )

        return {
            "deleted_count": count,
        }

    except HTTPException:
        raise

    except Exception:
        logger.exception("Could not clear all conversations.")

        raise HTTPException(
            status_code=500,
            detail="Could not clear conversations.",
        )
