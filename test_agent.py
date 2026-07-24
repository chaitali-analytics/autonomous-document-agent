from agents import run_agent

response = run_agent(
    "Create a project proposal for an AI customer support chatbot."
)

print(response.model_dump_json(indent=4))