"""Unit tests for the factory's own logic (no click checkout needed)."""
import importlib.util
import json
import textwrap
from pathlib import Path

import pytest

from forge.blueprint import Edit
from forge.blueprints import ALL_BLUEPRINTS
from forge.harbor_pkg import COMPUTE_REWARD
from forge.pipeline import Factory, reward
from forge.propose import diversity_guard, parse_proposal
from forge.repo import FactoryError, apply_edits, nodeid_to_key, parse_junit
from forge.serialize import dump, spec_from_dict


def test_nodeid_mapping_handles_classes_and_tricky_params():
    assert nodeid_to_key("tests/test_a.py::test_b") == "tests.test_a::test_b"
    assert nodeid_to_key("tests/test_types/test_x.py::TestC::test_d[1]") == "tests.test_types.test_x.TestC::test_d[1]"
    assert nodeid_to_key("tests/t.py::test_e[\\x1b[1;38:2::255m]") == "tests.t::test_e[\\x1b[1;38:2::255m]"


JUNIT = """<testsuites><testsuite>
<testcase classname="tests.test_f" name="test_new_1"/>
<testcase classname="tests.test_f" name="test_new_2"><failure/></testcase>
<testcase classname="tests.test_old" name="test_r"/>
</testsuite></testsuites>"""


def test_reward_rule_partial_and_regression():
    out = parse_junit(JUNIT)
    f2p = ["tests/test_f.py::test_new_1", "tests/test_f.py::test_new_2"]
    assert reward(out, f2p, ["tests/test_old.py::test_r"]) == 0.5
    out["tests.test_old::test_r"] = "failed"
    assert reward(out, f2p, ["tests/test_old.py::test_r"]) == 0.0


def test_shipped_reward_script_matches_factory(tmp_path):
    (tmp_path / "j.xml").write_text(JUNIT)
    (tmp_path / "f.json").write_text(json.dumps(["tests/test_f.py::test_new_1", "tests/test_f.py::test_new_2"]))
    (tmp_path / "p.json").write_text(json.dumps(["tests/test_old.py::test_r"]))
    script = tmp_path / "cr.py"
    script.write_text(COMPUTE_REWARD)
    import subprocess, sys
    out = subprocess.run([sys.executable, str(script), str(tmp_path / "j.xml"), str(tmp_path / "f.json"),
                          str(tmp_path / "p.json")], capture_output=True, text=True).stdout.strip()
    assert out == "0.5"


def test_anchor_must_be_unique(tmp_path):
    f = tmp_path / "x.py"
    f.write_text("a\na\n")
    with pytest.raises(FactoryError):
        apply_edits(tmp_path, [Edit("x.py", "a\n", "b", "replace")])


def test_blueprints_are_distinct_and_well_formed():
    specs = [s for b in ALL_BLUEPRINTS for s in b.tasks()]
    assert len(specs) >= 5
    assert len({s.task_id for s in specs}) == len(specs)
    assert len({s.category for s in specs}) >= 5
    for s in specs:
        assert s.test_module.startswith("test_forge_")
        assert len(s.mutants) >= 3
        assert s.novelty_terms
        # every spec survives a JSON round trip (same format as LLM proposals)
        assert spec_from_dict(json.loads(dump(s))).instruction == s.instruction


def test_diversity_guard_rejects_duplicates():
    specs = [s for b in ALL_BLUEPRINTS for s in b.tasks()]
    assert diversity_guard(specs[0], specs[1:]) is None
    assert diversity_guard(specs[0], specs) is not None


def test_parse_proposal_resolves_insertion_points():
    raw = json.dumps({"task_id": "Click Percent!", "edits": [{"insertion_point": "TYPES_NEW_CLASS", "text": "X"}]})
    d = parse_proposal("```json\n" + raw + "\n```")
    assert d["task_id"] == "click-percent-"
    assert d["edits"][0]["path"] == "src/click/types.py" and d["edits"][0]["mode"] == "before"
