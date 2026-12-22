"""Make a short video from a topic.

Usage (from agency/backend):
    python run_short.py "What is random forest and how does it work?"          # half-size preview
    python run_short.py "What is random forest and how does it work?" full     # full-size render
"""
import sys

try:  # make sure backend/.env is read even if no other module has loaded it yet
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from app.pipeline.short import make_short


def main() -> None:
    args = [a for a in sys.argv[1:] if a.lower() != "full"]
    full = len(args) != len(sys.argv) - 1
    if not args:
        sys.exit('usage: python run_short.py "your topic" [full]')
    topic = " ".join(args)
    video = make_short(topic, preview=not full)
    print("\nVideo:", video)


if __name__ == "__main__":
    main()