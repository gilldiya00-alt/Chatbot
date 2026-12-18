
import os
from dotenv import load_dotenv
from prompts import SYSTEM_PROMPT

load_dotenv()

# API CONFIGURATION
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

if not GROQ_API_KEY:
    raise ValueError("GROQ_API_KEY not found in .env file!")

# DATABASE CONFIGURATION
DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("DATABASE_URL not found in .env file!")

# DEFAULT AI MODEL
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")

# AVAILABLE AI MODELS
_configured_models = os.getenv(
    "GROQ_AVAILABLE_MODELS",
    GROQ_MODEL
)

AVAILABLE_MODELS = list(dict.fromkeys(
    model.strip()
    for model in _configured_models.split(",")
    if model.strip()
))

# Always include the default model
if GROQ_MODEL not in AVAILABLE_MODELS:
    AVAILABLE_MODELS.insert(0, GROQ_MODEL)

# RESPONSE CONFIGURATION
TEMPERATURE = float(os.getenv("TEMPERATURE", "0.7"))
MAX_TOKENS = int(os.getenv("MAX_TOKENS", "1024"))

# MESSAGE CONFIGURATION
MAX_MESSAGE_LENGTH = int(os.getenv("MAX_MESSAGE_LENGTH", "5000"))

# SYSTEM PROMPT
CHATBOT_SYSTEM_PROMPT = SYSTEM_PROMPT

print("Chatbot configuration loaded successfully!")
