
MAX_MESSAGE_LENGTH = 5000
MAX_TITLE_LENGTH = 255
MAX_FILE_SIZE = 2 * 1024 * 1024  # 2 MB


def validate_message(message: str):
    """Validate a user's chat message."""

    if not message or not message.strip():
        raise ValueError("Message cannot be empty.")

    message = message.strip()

    if len(message) > MAX_MESSAGE_LENGTH:
        raise ValueError(
            f"Message cannot exceed {MAX_MESSAGE_LENGTH} characters."
        )

    return message


def validate_title(title: str):
    """Validate a conversation title."""

    if not title or not title.strip():
        raise ValueError("Title cannot be empty.")

    title = title.strip()

    if len(title) > MAX_TITLE_LENGTH:
        raise ValueError(
            f"Title cannot exceed {MAX_TITLE_LENGTH} characters."
        )

    return title


def validate_file_size(file_size: int):
    """Validate an uploaded file's size."""

    if file_size <= 0:
        raise ValueError("File cannot be empty.")

    if file_size > MAX_FILE_SIZE:
        raise ValueError("File size cannot exceed 2 MB.")

    return True
