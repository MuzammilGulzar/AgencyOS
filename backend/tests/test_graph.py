from pathlib import Path

from app.graph.builder import graph

out = graph.invoke({"topic": "Convolutional neural networks", "sections": []})

print("=== RESEARCH NOTES ===")
print(out["research"])
print("\nApproved:", out["review"].approved)

Path("blog.md").write_text(out["draft"], encoding="utf-8")
print("Saved blog.md")