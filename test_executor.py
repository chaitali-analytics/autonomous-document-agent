import planner
import executor
from pprint import pprint

request = "Create a project proposal for an AI chatbot."

plan = planner.generate_plan(request)

content = executor.generate_content(
    request,
    plan
)

pprint(content)