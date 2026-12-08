import sys

from app.agents.fact_research import build_research

topic = " ".join(sys.argv[1:]) or "How does a neural network work?"
r = build_research(topic)
print("queries:", r["queries"])
for s in r["sources"]:
    print(f"{s['id']} [{s['type']}] {s['title']} ({len(s['text'])} chars)")
print("warnings:", r["warnings"])
print("\n" + r["notes"])