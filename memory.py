
# Store conversation history

conversation_history = []


def add_user_message(message):

    conversation_history.append({
        "role": "user",
        "content": message
    })


def add_ai_message(message):

    conversation_history.append({
        "role": "assistant",
        "content": message
    })


def get_history():

    return conversation_history


def clear_history():

    conversation_history.clear()
