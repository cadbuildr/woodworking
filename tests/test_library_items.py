"""woodworking as a library: Beam is a @part, mortise_and_tenon an @operation."""

import json

from cadbuildr.foundation import Assembly
from cadbuildr.foundation.library import get_manifest, stamp_of
from cadbuildr.foundation.library.evaluate import evaluate
from cadbuildr.woodworking import Beam, mortise_and_tenon


def test_manifest_items():
    manifest = get_manifest("cadbuildr.woodworking")
    items = {i["cls"]: i for i in manifest["items"]}
    beam = items["Beam"]
    assert beam["id"] == "woodworking:Beam" and beam["kind"] == "part"
    widgets = {i["name"]: i["widget"] for i in beam["inputs"]}
    assert widgets["width"]["kind"] == "number" and widgets["width"]["default"] == 45.0
    assert widgets["length"]["default"] == 600.0
    assert beam["anchors"][:2] == ["end_a", "end_b"]
    mt = items["mortise_and_tenon"]
    assert mt["kind"] == "operation"
    widgets = {i["name"]: i["widget"] for i in mt["inputs"]}
    assert widgets["tenon_beam"] == {
        "kind": "existing",
        "type": "Beam",
        "lookup": "pick",
    }
    assert widgets["face"] == {
        "kind": "enum",
        "options": ["px", "nx", "py", "ny"],
        "default": "px",
    }
    json.dumps(manifest)


def test_operation_still_works_and_is_not_evaluable():
    asm = Assembly()
    leg = Beam(45, 45, 700)
    rail = Beam(30, 60, 400)
    asm.add_component(leg)
    mortise_and_tenon(asm, rail, leg, face="px", at=500)
    assert stamp_of(leg)["inputs"]["length"] == 700
    assert evaluate({"item": "woodworking:mortise_and_tenon", "inputs": {}})[
        "error"
    ] == ("operations are not evaluable alone")
    assert evaluate({"item": "woodworking:Beam", "inputs": {"length": 250}})["ok"]
