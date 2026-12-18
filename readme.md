# Vibe Chat – AI Chatbot

## 1. Project Introduction

Vibe Chat is an AI-powered chatbot built using Python, FastAPI, Groq API, and PostgreSQL.

It allows users to interact with AI models through a modern web interface. Users can create conversations, save chat history, edit messages, regenerate AI responses, manage AI settings, and back up their data.

## 2. Features

- AI-powered conversations
- Real-time streaming AI responses
- Multiple AI model selection
- Create, rename, search, and delete conversations
- Edit messages and regenerate AI responses
- Persistent chat history using PostgreSQL
- AI settings management
- Token usage tracking
- Chat statistics
- Export individual conversations as TXT
- Import conversations from TXT
- Export and restore all conversations using JSON
- PostgreSQL database backup and restore
- Application logging and error handling

## 3. Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| FastAPI | Backend API framework |
| Groq API | AI model integration |
| PostgreSQL | Database |
| SQLAlchemy | Database interaction |
| HTML | Frontend structure |
| CSS | Frontend styling |
| JavaScript | Frontend functionality |
| Pydantic | Data validation |
| Uvicorn | Application server |

## 4. Project Folder Structure

```text
Basic-AI-Chatbot/
│
├── frontend/
│   ├── index.html
│   ├── style.css
│   └── app.js
│
├── exports/
├── logs/
├── .venv/
│
├── .env
├── .gitignore
├── backup_service.py
├── chat_service.py
├── cli_main.py
├── config.py
├── database.py
├── logger_config.py
├── main.py
├── memory.py
├── models.py
├── prompts.py
├── retry_handler.py
├── streaming.py
├── test_config.py
├── validators.py
├── web_app.py
├── requriment.txt
└── README.md
```

## 5. Installation

### Step 1: Clone or download the project

Open the project folder in VS Code.

### Step 2: Create a virtual environment

```powershell
python -m venv .venv
```

### Step 3: Activate the virtual environment

```powershell
.venv\Scripts\activate
```

### Step 4: Install dependencies

```powershell
pip install -r requriment.txt
```

## 6. Environment Configuration

Create a `.env` file in the project root.

Add the configuration values required by `config.py` and `database.py`.

Typical configuration includes:

- Groq API key
- PostgreSQL database connection details

**Important:** Never share your actual API keys or database passwords publicly.

## 7. Database Configuration

1. Install PostgreSQL.
2. Open pgAdmin.
3. Create the database named `Chatbot`.
4. Configure the database connection in your `.env` file.
5. Start the application so its database initialization can run.

## 8. Run the Application

Activate the virtual environment and run:

```powershell
uvicorn web_app:app --reload --port 8001
```

Open the chatbot in your browser:

```text
http://127.0.0.1:8001
```

To view API documentation, open:

```text
http://127.0.0.1:8001/docs
```

## 9. Database Backup and Restore

The project supports PostgreSQL database backup and restore.

- Database backups are stored in the `exports/` folder.
- Backup files use the `.dump` format.
- Database restore is configured to use the separate test database `Chatbot_Restore_Test`.

Always verify the restore destination before performing a restore.

## 10. Security Notes

- Keep API keys and database credentials inside `.env`.
- Do not upload `.env` to GitHub.
- Do not commit virtual environment folders.
- Keep database backups secure.
- Test database restoration before relying on a backup.

## 11. Future Improvements

Possible future enhancements include:

- User authentication
- User-specific conversations
- File upload and document-based chat
- Improved AI memory
- More AI provider integrations

## 12. Project Status

The core chatbot features have been implemented and tested, including chat functionality, conversation management, AI settings, token statistics, and backup and restore functionality.

**Project Name:** Vibe Chat – AI Chatbot

**Backend:** Python + FastAPI

**Database:** PostgreSQL

**AI Integration:** Groq API

## 6. Environment Configuration

Create a `.env` file in the root project folder.

Add the following configuration:

```env
GROQ_API_KEY=your_groq_api_key
DATABASE_URL=your_postgresql_database_url

# AI MODEL CONFIGURATION
GROQ_MODEL=openai/gpt-oss-20b
GROQ_AVAILABLE_MODELS=openai/gpt-oss-20b

# AI RESPONSE CONFIGURATION
TEMPERATURE=0.7
MAX_TOKENS=1024

# MESSAGE CONFIGURATION
MAX_MESSAGE_LENGTH=5000
```

### Environment Variables Explained

| Variable | Purpose |
|---|---|
| GROQ_API_KEY | Connects to the Groq API |
| DATABASE_URL | PostgreSQL database connection |
| GROQ_MODEL | Default AI model |
| GROQ_AVAILABLE_MODELS | Available AI models |
| TEMPERATURE | Controls AI response creativity |
| MAX_TOKENS | Maximum response token limit |
| MAX_MESSAGE_LENGTH | Maximum allowed message length |

**Important:** Replace the placeholder values with your actual credentials. Never upload your `.env` file to GitHub.

## 9. API Documentation

This project uses FastAPI to provide REST APIs.

After starting the application, developers can explore and test all available API endpoints using Swagger UI.

**Swagger UI:**

```text
http://127.0.0.1:8001/docs
```

**ReDoc:**

```text
http://127.0.0.1:8001/redoc
```

Swagger provides:
- Available API endpoints
- HTTP methods (GET, POST, PUT, DELETE)
- Request parameters
- Request body schemas
- API response details
- Interactive API testing