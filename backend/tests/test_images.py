"""Real images for nouns: licence filter, person-name guard, cache (also for 'nothing found'), fallback to the drawn
icon, planner guards, and drawing an image inside a badge. The network is replaced by fake answers."""
import io
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace as NS

from PIL import Image

from app.agents import video_planner as vp
from app.agents.video_planner import Moment, PartPlan, VideoPlan
from app.services import images as im

calls = []


def png_bytes(color=(200, 60, 60), size=(640, 480)):
    b = io.BytesIO()
    Image.new("RGB", size, color).save(b, "PNG")
    return b.getvalue()


def page(i, title, lic, desc="", w=800, h=600):
    return {"index": i, "title": "File:" + title, "imageinfo": [{"thumburl": f"http://x/{i}.png", "width": w, "height": h,
            "descriptionurl": "http://x/page", "extmetadata": {"LicenseShortName": {"value": lic},
            "Artist": {"value": "<b>A. Person</b>"}, "ImageDescription": {"value": desc}}}]}


def fake_get(url, **kw):
    calls.append(url)
    q = (kw.get("params") or {}).get("gsrsearch", "")
    if url.endswith("api.php"):
        if "brain" in q:
            pages = {"1": page(1, "Brain nc.jpg", "CC BY-NC 4.0"), "2": page(2, "Human brain diagram.jpg", "CC BY-SA 4.0"),
                     "3": page(3, "Brain logo.png", "CC0")}
        elif "Molaison" in q:
            pages = {"1": page(1, "Some other man.jpg", "Public domain")}
        elif "Hebb" in q:
            pages = {"1": page(1, "Donald Hebb portrait.jpg", "Public domain")}
        else:
            pages = {}
        return NS(json=lambda: {"query": {"pages": pages}} if pages else {}, content=b"")
    if "openverse" in url:
        return NS(json=lambda: {"results": []}, content=b"")
    return NS(content=png_bytes(), json=lambda: {})


def run():
    im._get = fake_get
    cache = Path(tempfile.mkdtemp())
    log = []
    r = im.find_image("brain", cache, log=log)
    assert r and r["title"] == "Human brain diagram.jpg" and r["license"] == "CC BY-SA 4.0" and Path(r["file"]).exists(), r   # NC and 'logo' refused
    n = len(calls)
    assert im.find_image("brain", cache)["file"] == r["file"] and len(calls) == n, "a repeat must come from the cache"
    assert im.find_image("Henry Molaison", cache, log=log) is None, "a portrait whose title lacks the name is refused"
    assert any("Molaison" in x for x in log)
    n = len(calls)
    assert im.find_image("Henry Molaison", cache) is None and len(calls) == n, "'nothing found' is cached too"
    h = im.find_image("Donald Hebb", cache)
    assert h and "Hebb" in h["title"], h
    assert im.looks_like_person("Donald Hebb") and not im.looks_like_person("human brain")
    assert im.licence_ok("CC BY 4.0") and im.licence_ok("Public domain") and not im.licence_ok("CC BY-NC-SA 4.0")
    assert "Human brain diagram.jpg" in im.credit_line(r)

    # network down: the video must not stop
    def dead(url, **kw):
        raise ConnectionError("slow")
    im._get = dead
    lg = []
    assert im.find_image("cortex", cache, log=lg) is None and len(lg) >= 2, lg

    # planner guards + swapping the icon
    im._get = fake_get
    text = ["The brain stores memories.", "Donald Hebb noticed it.", "Consolidation takes time."]
    data = {"scenes": [{"number": i, "title": "T", "location": "l", "mood": "m", "narration": t, "duration_sec": 2.5,
                        "start_sec": (i - 1) * 2.5, "end_sec": i * 2.5} for i, t in enumerate(text, 1)], "aspect_ratio": "9:16", "total_sec": 7.5}
    by = {i: NS(role="explain_process", concrete=False, explains="x", visual="diagram") for i in (1, 2, 3)}
    def M(n, labels, icons, images):
        return Moment(scene_number=n, point="p", form="badge", labels=labels, icons=icons, images=images, why="shows the thing named")
    plan = VideoPlan(parts=[PartPlan(part=1, idea="i", moments=[
        M(1, ["brain"], ["bulb"], ["human brain"]),
        M(2, ["Donald Hebb"], ["person"], ["Donald Hebb"]),
        M(3, ["Consolidation"], ["gear"], ["consolidation image"])])])
    mo, plog = vp.finalize(plan, data, by, {})
    b = {m.scene_number: m for m in mo}
    assert b[1].images == ["human brain"] and b[2].images == ["Donald Hebb"] and b[3].images[-1] == "", [m.images for m in mo]
    plan2 = VideoPlan(parts=[PartPlan(part=1, idea="i", moments=[M(1, ["brain"], ["bulb"], ["Marie Curie"])])])
    mo2, l2 = vp.finalize(plan2, {"scenes": data["scenes"][:1], "aspect_ratio": "9:16", "total_sec": 2.5}, by, {})
    assert mo2[0].images == [""] and any("names someone" in x for x in l2), l2        # a person not in the narration is dropped
    used = im.apply_images(mo, cache, 6, [])
    assert b[1].icons[0].startswith("img:") and b[1].icons[0].endswith("|brain"), b[1].icons
    assert len(used) == 2 and b[3].icons[-1] == "gear" and b[3].icons[0].startswith("img:"), (used, b[3].icons)   # the carried picture keeps its image
    spec = vp.moment_spec(b[1])
    assert spec["icons"][0].startswith("img:"), spec

    # draw it, and draw it again with the file gone (falls back to the icon)
    from PIL import ImageDraw
    from app.motion.templates import _icon
    canvas = Image.new("RGB", (400, 400), (20, 20, 40))
    d = ImageDraw.Draw(canvas)
    _icon(d, spec["icons"][0], 200, 200, 120, (255, 255, 255), (255, 200, 0), (20, 20, 40), alpha=1.0, circle=True)
    assert canvas.getpixel((200, 200)) != (20, 20, 40), "the image was not drawn"
    canvas2 = Image.new("RGB", (400, 400), (20, 20, 40))
    _icon(ImageDraw.Draw(canvas2), "img:/no/such/file.png|bulb", 200, 200, 120, (255, 255, 255), (255, 200, 0), (20, 20, 40))
    assert canvas2.getpixel((200, 200)) != (20, 20, 40), "the drawn icon must appear when the image is missing"
    print("images OK: licence filter, name guard, cache (also for nothing found), offline-safe, planner guards, drawn with fallback")


if __name__ == "__main__":
    run()