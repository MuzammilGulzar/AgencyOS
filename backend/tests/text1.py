from app.core.llm import get_llm
from app.graph.state import Plan

llm = get_llm().with_structured_output(Plan)

plan = llm.invoke("Create a blog plan with 5 sections on: Neural network")

print(type(plan))
print(plan.blog_title)
for t in plan.tasks:
    print(t.id, t.title, "->", t.brief)