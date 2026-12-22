from app.services.fit import fit_spec


def run():
    # invented enumerators and unspoken labels are removed; a lone label means a title card
    spec = {"template": "diagram", "layout": "fan_out", "headline": "Attention",
            "items": ["Token Weight A", "Token Weight B"], "items2": ["Central Token"]}
    s, notes = fit_spec(spec, "Attention assigns weight values to each token.", "Attention")
    assert s["template"] == "title_card" and notes, s
    # 'pick' for a sentence that chooses nothing is simplified to a flow of the grounded labels
    spec = {"template": "diagram", "layout": "pick", "items": ["Raw Model", "Instruction Following", "Random Output"],
            "items2": ["Instruction Following"]}
    s, _ = fit_spec(spec, "Afterwards, models are fine-tuned to follow instructions.", "Fine-Tuning")
    assert s["layout"] == "flow" and s["items"] == ["Raw Model", "Instruction Following"], s
    # a good diagram is left alone
    spec = {"template": "diagram", "layout": "flow", "items": ["Text Input", "Tokenization", "Embedding Layer"], "items2": []}
    s, notes = fit_spec(spec, "Text becomes tokens. An embedding layer converts each token.", "Embedding")
    assert s["layout"] == "flow" and len(s["items"]) == 3 and not notes, (s, notes)
    print("label fit OK")


if __name__ == "__main__":
    run()