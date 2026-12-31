from material_synthesis import MaterialSynthesisEngine


def test_lookup_element():
    r = MaterialSynthesisEngine.lookup_element("Fe")
    assert r["symbol"] == "Fe"
    assert r["properties"]


def test_synthesize_fails_closed_without_a_validated_material_model():
    r = MaterialSynthesisEngine.synthesize({"name": "Test Alloy", "family": "alloy"})
    assert r["status"] == "unavailable"
    assert r["material"] is None
    assert r["viable"] is None
    assert r["scores"]["confidence"] is None
