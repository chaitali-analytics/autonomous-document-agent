from llm import chat_completion

messages = [
    {
        "role": "user",
        "content": "Say hello in one sentence."
    }
]

response = chat_completion(messages)

print(response)