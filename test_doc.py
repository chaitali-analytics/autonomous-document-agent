import planner
import executor

from document_generator import build_docx

request = "Create a proposal for an AI chatbot."

plan = planner.generate_plan(request)

content = executor.generate_content(request, plan)

path = build_docx(
    content,
    plan["document_type"],
    request
)

print(path)