from config import (
    GROQ_API_KEY,
    DATABASE_URL,
    GROQ_MODEL,
    TEMPERATURE,
    MAX_TOKENS,
    MAX_MESSAGE_LENGTH,
    CHATBOT_SYSTEM_PROMPT,
)

print("\n========== CONFIGURATION TEST ==========")

print("API Key Loaded:", bool(GROQ_API_KEY))
print("Database URL Loaded:", bool(DATABASE_URL))
print("AI Model:", GROQ_MODEL)
print("Temperature:", TEMPERATURE)
print("Maximum Tokens:", MAX_TOKENS)
print("Maximum Message Length:", MAX_MESSAGE_LENGTH)
print("System Prompt Loaded:", bool(CHATBOT_SYSTEM_PROMPT))

print("\nConfiguration test completed!")