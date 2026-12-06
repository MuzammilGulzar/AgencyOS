import sys

from app.pipeline.short import make_short

args = [a for a in sys.argv[1:] if a != "full"]
if not args:
    raise SystemExit('Usage: python run_short.py "your topic" [full]')
make_short(" ".join(args), preview="full" not in sys.argv)