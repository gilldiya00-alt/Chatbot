
import os

from dotenv import load_dotenv
from groq import Groq

from prompts import SYSTEM_PROMPT

from database import init_db

from chat_service import (
    create_conversation,
    save_message,
    get_messages
)


# Load environment variables
load_dotenv()

# Get Groq API key
api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise ValueError("GROQ_API_KEY not found!")

# Initialize Groq client
client = Groq(api_key=api_key)


# Initialize database
init_db()

# Create a new conversation
conversation_id = create_conversation()

print("==============================")
print("       MY AI CHATBOT")
print("==============================")

print("Personality: Gen Z 😎")
print("Database: PostgreSQL")
print("Type 'exit' to stop.")
print("Type 'clear' for a new conversation.\n")


# Main chatbot loop
while True:

    user_message = input("You: ").strip()

    if not user_message:
        continue

    # Exit chatbot
    if user_message.lower() == "exit":

        print("Chatbot: Bye bro! Catch you later! ✌️")
        break

    # Start a fresh conversation
    if user_message.lower() == "clear":

        conversation_id = create_conversation()

        print("Chatbot: Fresh chat started! 😎\n")
        continue

    try:

        # Save user message in PostgreSQL
        save_message(
            conversation_id,
            "user",
            user_message
        )

        # Get conversation history from PostgreSQL
        history = get_messages(conversation_id)

        # Send request to Groq
        response = client.chat.completions.create(

            model="openai/gpt-oss-20b",

            messages=[
                {
                    "role": "system",
                    "content": SYSTEM_PROMPT
                }
            ] + history
        )

        # Extract AI response
        ai_response = response.choices[0].message.content

        # Save AI response in PostgreSQL
        save_message(
            conversation_id,
            "assistant",
            ai_response
        )

        print("Chatbot:", ai_response)
        print()

    except Exception as e:

        print("Error:", e)
        print()
