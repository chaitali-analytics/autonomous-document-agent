import planner
from pprint import pprint

plan = planner.generate_plan(
    "Create a project proposal for an AI chatbot."
)

pprint(plan)