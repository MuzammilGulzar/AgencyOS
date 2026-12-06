from pathlib import Path

from app.agents.packager import package, render_markdown

script = Path("short_script.md").read_text(encoding="utf-8")
p = package("Convolutional neural networks", "short", script)

md = render_markdown(p, "short")
Path("production").mkdir(exist_ok=True)
Path("production/short_packaging.md").write_text(md, encoding="utf-8")
print(md)