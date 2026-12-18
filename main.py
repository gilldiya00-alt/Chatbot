"""Run the Basic AI Chatbot web application."""
import webbrowser
from threading import Timer
import uvicorn
from database import init_db
from web_app import app

HOST = "127.0.0.1"
PORT = 8001

if __name__ == "__main__":
    init_db()
    url = f"http://{HOST}:{PORT}"
    Timer(1.5, lambda: webbrowser.open(url)).start()
    print("\nBASIC AI CHATBOT is starting...")
    print(f"Open your browser at: {url}")
    print("Press CTRL+C to stop the server.\n")
    uvicorn.run(app, host=HOST, port=PORT, reload=False)
