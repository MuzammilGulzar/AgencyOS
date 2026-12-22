from ..graph.video_models import Storyboard


def merge_short_beats(board: Storyboard, min_words: int = 7) -> Storyboard:
    """Merge any scene with fewer than min_words spoken words into a neighbour.

    A scene under about 2.5 seconds is too short for a diagram to finish animating. Narration stays
    word for word and in order; only the scene boundaries change. Safe to run twice.
    """
    scenes = [s.model_copy() for s in board.scenes]
    i = 0
    while i < len(scenes) and len(scenes) > 1:
        if len(scenes[i].narration.split()) >= min_words:
            i += 1
            continue
        j = i + 1 if i + 1 < len(scenes) else i - 1
        lo, hi = min(i, j), max(i, j)
        a, b = scenes[lo], scenes[hi]
        base = a if len(a.narration.split()) >= len(b.narration.split()) else b
        merged = base.model_copy(update={
            "narration": f"{a.narration.strip()} {b.narration.strip()}",
            "transition": b.transition,
            "on_screen_text": base.on_screen_text or a.on_screen_text or b.on_screen_text,
        })
        scenes[lo:hi + 1] = [merged]
        i = max(lo - 1, 0)
    for n, s in enumerate(scenes, 1):
        s.number = n
    return board.model_copy(update={"scenes": scenes})