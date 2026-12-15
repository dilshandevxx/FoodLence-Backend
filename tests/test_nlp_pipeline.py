from __future__ import annotations

import numpy as np

from ml import inference


def test_segment_handles_wrapped_newlines_and_preserves_phrase():
    assert inference.segment("Ingredients:\nwhole\nwheat flour,\nsalt") == [
        "whole wheat flour",
        "salt",
    ]


def test_segment_preserves_nested_parenthetical_compound():
    assert inference.segment("Ingredients: Edible oil (palm, sunflower), sugar") == [
        "Edible oil (palm, sunflower)",
        "sugar",
    ]


def test_contains_is_non_precautionary_and_may_contain_is_precautionary():
    parts = inference.segment(
        "Ingredients: sugar. Contains: milk, soy. May contain: peanuts. Nutrition Facts"
    )
    assert parts == ["sugar", "milk", "soy", "May contain: peanuts"]
    assert not inference.is_precautionary("milk")
    assert inference.is_precautionary(parts[-1])


def test_wrapped_precautionary_declarations_are_separate():
    parts = inference.segment(
        "Ingredients: rice flour\nMay contain\ntraces of peanuts and tree nuts"
    )
    assert parts == ["rice flour", "May contain: peanuts and tree nuts"]
    assert inference.is_precautionary(parts[-1])


def test_percentages_are_removed_from_model_input_but_preserved_in_raw_segment(monkeypatch):
    class FakeModel:
        classes_ = np.array(["salt", "wheat_flour"])

        def predict_proba(self, values):
            self.values = values
            return np.array([[0.1, 0.9]])

    fake = FakeModel()
    monkeypatch.setattr(
        inference,
        "load_model",
        lambda: {"pipeline": fake, "metadata": {"version": "test-version"}},
    )
    result = inference.predict_ingredients("Ingredients: Wheat flour (38%)")
    assert result[0]["raw_segment"] == "Wheat flour (38%)"
    assert result[0]["model_input"] == "Wheat flour"
    assert fake.values == ["Wheat flour"]
    assert result[0]["predicted_entity"] == "wheat_flour"


def test_predict_contract_and_low_confidence_flag(monkeypatch):
    class FakeModel:
        classes_ = np.array(["salt", "wheat_flour"])

        def predict_proba(self, values):
            return np.array([[0.55, 0.45], [0.05, 0.95]])

    monkeypatch.setattr(
        inference,
        "load_model",
        lambda: {"pipeline": FakeModel(), "metadata": {"version": "test-version"}},
    )
    result = inference.predict_ingredients("Ingredients: sugar, wheat flour", threshold=0.75)
    assert len(result) == 2
    assert result[0]["is_low_confidence"] is True
    assert result[1]["is_low_confidence"] is False
    assert all({"raw_segment", "predicted_entity", "confidence", "is_low_confidence", "is_precautionary", "model_version"} <= set(row) for row in result)


def test_cpu_prediction_smoke_is_bounded(monkeypatch):
    import time

    class FakeModel:
        classes_ = np.array(["salt"])

        def predict_proba(self, values):
            return np.ones((len(values), 1))

    monkeypatch.setattr(
        inference,
        "load_model",
        lambda: {"pipeline": FakeModel(), "metadata": {"version": "test-version"}},
    )
    start = time.perf_counter()
    result = inference.predict_ingredients("Ingredients: " + ", ".join(["salt"] * 50))
    elapsed = time.perf_counter() - start
    assert len(result) == 50
    assert elapsed < 1.0
