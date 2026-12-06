from pathlib import Path

from app.graph.builder import script_graph

blog = Path("blog.md").read_text(encoding="utf-8")
topic = blog.splitlines()[0].lstrip("# ").strip()  # the blog's title line

out = script_graph.invoke({"topic": topic, "draft": blog, "formats": ["long", "short"]})

Path("long_script.md").write_text(out.get("long_script", ""), encoding="utf-8")
Path("short_script.md").write_text(out.get("short_script", ""), encoding="utf-8")
print("Long script words:", len(out.get("long_script", "").split()))
print("Short script words:", len(out.get("short_script", "").split()))