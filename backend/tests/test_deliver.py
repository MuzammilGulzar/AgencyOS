"""Thumbnail, attribution and deliverables.json. No model request."""
import json
import tempfile
from pathlib import Path

from app.services.deliver import attribution, clean_title, make_thumbnail, write_deliverables


def run():
    d = Path(tempfile.mkdtemp())
    (d / "video").mkdir()
    clip = d / "c.mp4"
    clip.write_bytes(b"x")
    data = {"scenes": [{"number": 1, "clip": {"file": str(clip), "credit": "Video by A on Pexels", "id": "p1"}, "bg": None},
                       {"number": 2, "clip": None, "bg": {"file": str(clip), "credit": "AI-generated video (Google Gemini Omni)", "id": "gen2"}}]}
    a = attribution(data)
    assert a["stock_credits"] == ["Video by A on Pexels"] and a["disclose_synthetic"] and a["ai_generated_clips"][0]["scene"] == 2, a
    assert clean_title("how do we remember things?") == "HOW DO WE REMEMBER THINGS"
    assert clean_title("one two three four five six seven eight") == "ONE TWO THREE FOUR FIVE SIX"
    out = d / "t.png"
    make_thumbnail(None, "HOW DO WE REMEMBER THINGS", out)
    assert out.exists() and out.stat().st_size > 5000
    vid = d / "video" / "final.mp4"
    vid.write_bytes(b"x")
    r = write_deliverables(d, vid, data, {"passed": True, "issues": []}, "TITLE", False)
    assert r["ready_to_upload"] and r["disclose_synthetic"] and (d / "deliverables.json").exists() and (d / "thumbnail.png").exists(), r
    r2 = write_deliverables(d, vid, data, {"passed": False, "issues": ["blank frames"]}, "TITLE", False)
    assert not r2["ready_to_upload"] and r2["qc_issues"] == ["blank frames"], r2
    assert not write_deliverables(d, vid, data, {"passed": True, "issues": []}, "T", True)["ready_to_upload"]   # a preview is never ready
    print("deliver OK: thumbnail, attribution with AI disclosure, deliverables.json, preview never ready")


if __name__ == "__main__":
    run()