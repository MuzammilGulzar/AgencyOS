from pathlib import Path

from app.graph.builder import long_script_writer, short_script_writer

blog = Path("blog.md").read_text(encoding="utf-8")
state = {"topic": "Convolutional neural networks", "draft": blog}

print(long_script_writer(state)["long_script"][:1500])
print("\n==========\n")
print(short_script_writer(state)["short_script"])