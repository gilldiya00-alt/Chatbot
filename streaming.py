
def stream_response(client, messages):

    response = client.chat.completions.create(
        model="openai/gpt-oss-20b",
        messages=messages,
        stream=True
    )

    full_response = ""
    usage = None

    for chunk in response:

        # Capture usage if the SDK provides it
        if getattr(chunk, "usage", None) is not None:
            usage = chunk.usage

        if not chunk.choices:
            continue

        content = chunk.choices[0].delta.content

        if content:
            print(content, end="", flush=True)
            full_response += content

    print()

    return full_response, usage




