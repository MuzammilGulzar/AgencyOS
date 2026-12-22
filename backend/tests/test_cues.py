"""Checks that each animated step is timed to the word the narrator says. No rendering, no models.
Run from backend/:  python -m tests.test_cues
"""
from app.services.cues import attach_cues, cue_times

# real word timestamps from the neural-network run (scene 4, "Adjustable Weights")
W = [("Connected", 15.2), ("nodes", 15.42), ("receive", 15.64), ("real", 16.2), ("number", 16.54),
     ("signals", 16.94), ("and", 17.7), ("multiply", 18.1), ("them", 18.42), ("by", 18.9),
     ("adjustable", 19.14), ("weights", 19.54), ("to", 20.02), ("set", 20.42), ("connection", 20.6),
     ("strength.", 20.88), ("Data", 22.16)]
WORDS = [{"word": w, "start": s, "end": s + 0.3} for w, s in W]
HIST = [{"word": w, "start": s, "end": s + 0.3} for w, s in
        [("Warren", 4.66), ("McCulloch", 4.96), ("created", 6.94), ("the", 7.22), ("artificial", 7.44),
         ("neuron", 7.82), ("in", 8.28), ("1943.", 9.04), ("The", 9.9), ("perceptron", 10.5), ("followed", 11.2),
         ("in", 11.6), ("1958.", 12.0)]]


def run():
    t = cue_times(["Real Signals", "Adjustable Weights", "Connection Strength"], WORDS, 14.8, 7.0)
    assert t and abs(t[0] - (16.2 - 14.8 - 0.12)) < 0.01, t          # "real signals" at "real"
    assert abs(t[1] - (19.14 - 14.8 - 0.12)) < 0.01, t               # "adjustable weights" at "adjustable"
    assert abs(t[2] - (20.6 - 14.8 - 0.12)) < 0.01, t                # "connection strength" at "connection"
    assert all(b - a >= 0.3 for a, b in zip(t, t[1:])), t
    assert cue_times(["Totally unrelated words"], WORDS, 14.8, 7.0) is None  # nothing matches: no cues
    y = cue_times(["1943", "1958"], HIST, 4.3, 8.0, as_year=True)
    assert y and abs(y[0] - (9.04 - 4.3 - 0.12)) < 0.01 and y[1] > y[0], y   # years matched to the spoken year

    data = {"scenes": [{"number": 1, "start_sec": 14.8, "duration_sec": 7.0, "graphic": {"spec": dict(
        template="diagram", layout="flow", items=["Real Signals", "Adjustable Weights", "Connection Strength"],
        items2=[], bullets=[], labels=[], values=[])}}]}
    assert attach_cues(data, WORDS) == 1
    assert len(data["scenes"][0]["graphic"]["spec"]["cues"]) == 3
    print("cue timing OK:", [round(x, 2) for x in t], "| years", [round(x, 2) for x in y])


if __name__ == "__main__":
    run()