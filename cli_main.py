
import os
import re

from dotenv import load_dotenv
from groq import Groq

from prompts import SYSTEM_PROMPT
from database import init_db, SessionLocal
from models import Message
from streaming import stream_response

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
    edit_message
)


# ==========================================
# CONFIGURATION
# ==========================================

load_dotenv()

MODEL = "openai/gpt-oss-20b"

api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise ValueError("GROQ_API_KEY not found in .env file!")

client = Groq(api_key=api_key)


# ==========================================
# GENERATE CONVERSATION TITLE
# ==========================================

def generate_conversation_title(user_message):

    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": "Generate a short conversation title in 3 to 6 words."
            },
            {
                "role": "user",
                "content": user_message
            }
        ],
        temperature=0.5,
        max_tokens=30
    )

    return response.choices[0].message.content.strip()


# ==========================================
# SHOW ALL CONVERSATIONS
# ==========================================

def show_conversations():

    conversations = get_all_conversations()

    if not conversations:
        print("\nNo previous conversations found.")
        return

    print("\n========== PREVIOUS CONVERSATIONS ==========")

    for conversation in conversations:

        print(
            f"ID: {conversation['id']} | "
            f"Title: {conversation['title']} | "
            f"Created: {conversation['created_at']}"
        )


# ==========================================
# SHOW TOKEN USAGE
# ==========================================

def show_token_usage(conversation_id):

    usage = get_usage_summary(conversation_id)

    if not usage:
        print("\nNo token usage information available.")
        return

    print("\n========== TOKEN USAGE ==========")

    print(f"Prompt Tokens: {usage['prompt_tokens']}")
    print(f"Completion Tokens: {usage['completion_tokens']}")
    print(f"Total Tokens: {usage['total_tokens']}")


# ==========================================
# EXPORT CONVERSATION
# ==========================================

def export_conversation(conversation_id):

    messages = get_messages(conversation_id)

    if not messages:
        print("\nNo messages available to export.")
        return

    os.makedirs("exports", exist_ok=True)

    file_path = f"exports/conversation_{conversation_id}.txt"

    try:

        with open(file_path, "w", encoding="utf-8") as file:

            file.write(f"Conversation ID: {conversation_id}\n")
            file.write("=" * 50 + "\n\n")

            for message in messages:

                role = message["role"].upper()
                content = message["content"]

                file.write(f"{role}:\n{content}\n\n")

        print("\nConversation exported successfully!")
        print(f"File location: {file_path}")

    except Exception as e:
        print(f"\nError exporting conversation: {e}")


# ==========================================
# IMPORT CONVERSATION FROM TXT FILE
# ==========================================

def import_conversation():

    file_path = input(
        "\nEnter the TXT file path to import: "
    ).strip().strip('"')

    if not file_path:
        print("\nFile path cannot be empty.")
        return

    if not os.path.isfile(file_path):
        print("\nFile not found. Please check the file path.")
        return

    if not file_path.lower().endswith(".txt"):
        print("\nOnly TXT files are supported.")
        return

    try:

        with open(file_path, "r", encoding="utf-8") as file:
            content = file.read()

        pattern = r"(?m)^(USER|ASSISTANT):[ \t]*$"

        matches = list(re.finditer(pattern, content))

        if not matches:
            print("\nNo valid messages found in this file.")
            return

        imported_messages = []

        for index, match in enumerate(matches):

            role = match.group(1).lower()

            start = match.end()

            if index + 1 < len(matches):
                end = matches[index + 1].start()
            else:
                end = len(content)

            message_content = content[start:end].strip()

            if message_content:

                imported_messages.append({
                    "role": role,
                    "content": message_content
                })

        if not imported_messages:
            print("\nNo messages available to import.")
            return

        title = os.path.splitext(
            os.path.basename(file_path)
        )[0]

        conversation_id = create_conversation(title)

        for message in imported_messages:

            save_message(
                conversation_id,
                message["role"],
                message["content"]
            )

        print("\nConversation imported successfully!")
        print(f"New Conversation ID: {conversation_id}")
        print(f"Imported Messages: {len(imported_messages)}")
        print(f"Conversation Title: {title}")

    except Exception as e:
        print(f"\nError importing conversation: {e}")


# ==========================================
# DELETE ONE CONVERSATION
# ==========================================

def delete_existing_conversation():

    show_conversations()

    conversation_id = input(
        "\nEnter conversation ID to delete: "
    ).strip()

    if not conversation_id.isdigit():
        print("\nPlease enter a valid conversation ID.")
        return

    conversation_id = int(conversation_id)

    if not get_conversation(conversation_id):
        print("\nConversation not found.")
        return

    confirmation = input(
        "Are you sure you want to delete this conversation? (yes/no): "
    ).strip().lower()

    if confirmation == "yes":

        deleted = delete_conversation(conversation_id)

        if deleted:
            print("\nConversation deleted successfully!")
        else:
            print("\nCould not delete conversation.")

    else:
        print("\nDeletion cancelled.")


# ==========================================
# SEARCH CONVERSATIONS
# ==========================================

def search_existing_conversations():

    keyword = input(
        "\nEnter title keyword to search: "
    ).strip()

    if not keyword:
        print("\nPlease enter a search keyword.")
        return

    results = search_conversations(keyword)

    if not results:
        print("\nNo matching conversations found.")
        return

    print("\n========== SEARCH RESULTS ==========")

    for conversation in results:

        print(
            f"ID: {conversation['id']} | "
            f"Title: {conversation['title']} | "
            f"Created: {conversation['created_at']}"
        )


# ==========================================
# RENAME CONVERSATION
# ==========================================

def rename_existing_conversation():

    show_conversations()

    conversation_id = input(
        "\nEnter conversation ID to rename: "
    ).strip()

    if not conversation_id.isdigit():
        print("\nPlease enter a valid conversation ID.")
        return

    conversation_id = int(conversation_id)

    if not get_conversation(conversation_id):
        print("\nConversation not found.")
        return

    new_title = input("Enter new conversation title: ").strip()

    if not new_title:
        print("\nTitle cannot be empty.")
        return

    renamed = rename_conversation(conversation_id, new_title)

    if renamed:
        print("\nConversation renamed successfully!")
    else:
        print("\nCould not rename conversation.")


# ==========================================
# CONVERSATION STATISTICS
# ==========================================

def show_conversation_statistics():

    stats = get_conversation_statistics()

    if stats is None:
        print("\nCould not retrieve statistics.")
        return

    print("\n========== CHATBOT STATISTICS ==========")

    print(f"Total Conversations: {stats['total_conversations']}")
    print(f"Total Messages: {stats['total_messages']}")
    print(f"User Messages: {stats['user_messages']}")
    print(f"AI Responses: {stats['ai_responses']}")

    most_active = stats["most_active_conversation"]

    if most_active:

        print("\nMost Active Conversation:")

        print(f"ID: {most_active['id']}")
        print(f"Title: {most_active['title']}")
        print(f"Messages: {most_active['message_count']}")

    else:
        print("\nNo conversation activity yet.")


# ==========================================
# CLEAR ALL CONVERSATIONS
# ==========================================

def clear_all_existing_conversations():

    conversations = get_all_conversations()

    if not conversations:
        print("\nNo conversations available to clear.")
        return

    print(
        f"\nYou currently have {len(conversations)} conversations."
    )

    confirmation = input(
        "\nAre you sure you want to delete ALL conversations?\n"
        "Type YES to confirm: "
    ).strip()

    if confirmation == "YES":

        deleted_count = clear_all_conversations()

        if deleted_count is not None:
            print(
                f"\n{deleted_count} conversations deleted successfully!"
            )
        else:
            print("\nCould not clear conversations.")

    else:
        print("\nDeletion cancelled.")


# ==========================================
# EDIT EXISTING CHAT MESSAGE
# ==========================================

def edit_existing_message(conversation_id):

    messages = get_messages_with_ids(conversation_id)

    user_messages = [
        message for message in messages
        if message["role"] == "user"
    ]

    if not user_messages:
        print("\nNo user messages available to edit.")
        return

    print("\n========== YOUR PREVIOUS MESSAGES ==========")

    for message in user_messages:

        print(f"\nMessage ID: {message['id']}")
        print(f"You: {message['content']}")

    message_id = input(
        "\nEnter the Message ID you want to edit: "
    ).strip()

    if not message_id.isdigit():
        print("\nPlease enter a valid message ID.")
        return

    message_id = int(message_id)

    selected_message = next(
        (m for m in user_messages if m["id"] == message_id),
        None
    )

    if not selected_message:
        print("\nUser message not found.")
        return

    print(f"\nOld message: {selected_message['content']}")

    new_content = input(
        "\nEnter your corrected message: "
    ).strip()

    if not new_content:
        print("\nMessage cannot be empty.")
        return

    if new_content == selected_message["content"]:
        print("\nNo changes detected.")
        return

    confirmation = input(
        "\nSave this change and regenerate the AI response? (yes/no): "
    ).strip().lower()

    if confirmation != "yes":
        print("\nEdit cancelled.")
        return

    updated = edit_message(
        conversation_id,
        message_id,
        new_content
    )

    if not updated:
        print("\nCould not update the message.")
        return

    print("\nMessage updated successfully!")

    history = get_messages(conversation_id)

    messages_for_ai = [
        {
            "role": "system",
            "content": SYSTEM_PROMPT
        }
    ]

    messages_for_ai.extend(history)

    print("\nAI: ", end="", flush=True)

    try:

        assistant_response, usage = stream_response(
            client,
            messages_for_ai
        )

        save_message(
            conversation_id,
            "assistant",
            assistant_response
        )

        if usage is not None:

            save_token_usage(
                conversation_id=conversation_id,
                model=MODEL,
                prompt_tokens=usage.prompt_tokens,
                completion_tokens=usage.completion_tokens,
                total_tokens=usage.total_tokens
            )

        print("\nUpdated AI response saved!")

    except Exception as e:

        print(f"\nError generating updated response: {e}")
        print(
            "\nYour edited message is saved. "
            "You can continue the conversation to get a new response."
        )


# ==========================================
# REGENERATE AN EXISTING AI RESPONSE
# ==========================================

def regenerate_ai_response(conversation_id):

    messages = get_messages_with_ids(conversation_id)

    assistant_messages = [
        message for message in messages
        if message["role"] == "assistant"
    ]

    if not assistant_messages:
        print("\nNo AI responses available to regenerate.")
        return

    print("\n========== PREVIOUS AI RESPONSES ==========")

    for message in assistant_messages:
        preview = message["content"].replace("\n", " ")
        if len(preview) > 120:
            preview = preview[:120] + "..."

        print(f"\nMessage ID: {message['id']}")
        print(f"AI: {preview}")

    message_id = input(
        "\nEnter the AI response ID to regenerate: "
    ).strip()

    if not message_id.isdigit():
        print("\nPlease enter a valid message ID.")
        return

    message_id = int(message_id)

    selected_message = next(
        (message for message in assistant_messages
         if message["id"] == message_id),
        None
    )

    if not selected_message:
        print("\nAI response not found.")
        return

    confirmation = input(
        "\nRegenerate this response? Later messages will be removed. (yes/no): "
    ).strip().lower()

    if confirmation != "yes":
        print("\nRegeneration cancelled.")
        return

    # Build context using only messages before the selected AI response.
    history_before_response = [
        {"role": message["role"], "content": message["content"]}
        for message in messages
        if message["id"] < message_id
    ]

    if not history_before_response or history_before_response[-1]["role"] != "user":
        print("\nCould not find the user message for this AI response.")
        return

    messages_for_ai = [
        {"role": "system", "content": SYSTEM_PROMPT}
    ]
    messages_for_ai.extend(history_before_response)

    print("\nAI: ", end="", flush=True)

    try:
        # Generate first. If the API fails, the existing conversation stays intact.
        assistant_response, usage = stream_response(
            client,
            messages_for_ai
        )

        # Only after successful generation, remove the selected response
        # and every later message to keep the conversation consistent.
        db = SessionLocal()
        try:
            db.query(Message).filter(
                Message.conversation_id == conversation_id,
                Message.id >= message_id
            ).delete(synchronize_session=False)
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

        save_message(
            conversation_id,
            "assistant",
            assistant_response
        )

        if usage is not None:
            save_token_usage(
                conversation_id=conversation_id,
                model=MODEL,
                prompt_tokens=usage.prompt_tokens,
                completion_tokens=usage.completion_tokens,
                total_tokens=usage.total_tokens
            )

        print("\nNew AI response saved successfully!")

    except Exception as e:
        print(f"\nError regenerating response: {e}")
        print("If Groq generation failed, your existing conversation remains unchanged.")


# ==========================================
# CHAT FUNCTION
# ==========================================

def chat(conversation_id):

    print("\nChat started!")

    print("Type 'exit' to return to the main menu.")
    print("Type 'clear' to see chat history instructions.")
    print("Type 'usage' to view token usage.")
    print("Type 'export' to export this conversation.")
    print("Type 'edit' to edit an earlier user message.")
    print("Type 'regenerate' to regenerate an earlier AI response.")

    while True:

        user_input = input("\nYou: ").strip()

        if not user_input:
            continue

        if user_input.lower() == "exit":

            print("\nReturning to main menu...")
            break

        if user_input.lower() == "clear":

            print(
                "\nYour conversation is stored in the database. "
                "Use the main menu delete option to remove it."
            )
            continue

        if user_input.lower() == "usage":

            show_token_usage(conversation_id)
            continue

        if user_input.lower() == "export":

            export_conversation(conversation_id)
            continue

        if user_input.lower() == "edit":

            edit_existing_message(conversation_id)
            continue

        if user_input.lower() == "regenerate":

            regenerate_ai_response(conversation_id)
            continue

        existing_messages = get_messages(conversation_id)

        if not existing_messages:

            try:

                title = generate_conversation_title(user_input)

                update_conversation_title(
                    conversation_id,
                    title
                )

                print(f"\nConversation title: {title}")

            except Exception as e:
                print(f"\nCould not generate title: {e}")

        save_message(
            conversation_id,
            "user",
            user_input
        )

        history = get_messages(conversation_id)

        messages = [
            {
                "role": "system",
                "content": SYSTEM_PROMPT
            }
        ]

        messages.extend(history)

        print("\nAI: ", end="", flush=True)

        try:

            assistant_response, usage = stream_response(
                client,
                messages
            )

            save_message(
                conversation_id,
                "assistant",
                assistant_response
            )

            if usage is not None:

                save_token_usage(
                    conversation_id=conversation_id,
                    model=MODEL,
                    prompt_tokens=usage.prompt_tokens,
                    completion_tokens=usage.completion_tokens,
                    total_tokens=usage.total_tokens
                )

        except Exception as e:
            print(f"\nError generating response: {e}")


# ==========================================
# MAIN MENU
# ==========================================

def main():

    init_db()

    while True:

        print("\n================================")
        print("       BASIC AI CHATBOT")
        print("================================")

        print("\n1. Start new conversation")
        print("2. View previous conversations")
        print("3. Continue previous conversation")
        print("4. Delete a conversation")
        print("5. Search conversations")
        print("6. Rename a conversation")
        print("7. Conversation statistics")
        print("8. Clear all conversations")
        print("9. Import conversation from TXT")
        print("10. Exit")

        choice = input("\nEnter your choice: ").strip()

        if choice == "1":

            conversation_id = create_conversation()

            print(
                f"\nNew conversation started! ID: {conversation_id}"
            )

            chat(conversation_id)

        elif choice == "2":

            show_conversations()

        elif choice == "3":

            show_conversations()

            conversation_id = input(
                "\nEnter conversation ID to continue: "
            ).strip()

            if not conversation_id.isdigit():
                print("\nPlease enter a valid conversation ID.")
                continue

            conversation_id = int(conversation_id)

            if get_conversation(conversation_id):
                chat(conversation_id)
            else:
                print("\nConversation not found.")

        elif choice == "4":

            delete_existing_conversation()

        elif choice == "5":

            search_existing_conversations()

        elif choice == "6":

            rename_existing_conversation()

        elif choice == "7":

            show_conversation_statistics()

        elif choice == "8":

            clear_all_existing_conversations()

        elif choice == "9":

            import_conversation()

        elif choice == "10":

            print("\nGoodbye! See you again!")
            break

        else:

            print(
                "\nInvalid choice! Please enter a number between 1 and 10."
            )


# ==========================================
# APPLICATION ENTRY POINT
# ==========================================

if __name__ == "__main__":
    main()
