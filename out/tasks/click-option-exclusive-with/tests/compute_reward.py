"""Reward rule from the Innodata brief.

* any pass_to_pass (regression) test not passing -> 0.0
* otherwise share of fail_to_pass (feature) tests that pass (1.0 = all)
Prints the reward to stdout. Details go to stderr for debugging.
"""
import json
import sys
import xml.etree.ElementTree as ET


def key(nodeid):
    base, bracket, params = nodeid.partition("[")  # parametrize ids may contain '::'
    path, *rest = base.split("::")
    mod = path[:-3].replace("/", ".") if path.endswith(".py") else path.replace("/", ".")
    return ".".join([mod, *rest[:-1]]) + "::" + rest[-1] + bracket + params


def main(junit, f2p_path, p2p_path):
    outcomes = {}
    try:
        root = ET.parse(junit).getroot()
    except Exception as exc:  # no report -> environment problem, fail closed
        print(f"cannot read junit: {exc}", file=sys.stderr)
        print("0")
        return
    for tc in root.iter("testcase"):
        k = tc.get("classname", "") + "::" + tc.get("name", "")
        if tc.find("failure") is not None or tc.find("error") is not None:
            outcomes[k] = "failed"
        elif tc.find("skipped") is not None:
            outcomes[k] = "skipped"
        else:
            outcomes[k] = "passed"
    f2p = json.load(open(f2p_path, encoding="utf-8"))
    p2p = json.load(open(p2p_path, encoding="utf-8"))
    broken = [t for t in p2p if outcomes.get(key(t)) != "passed"]
    if broken:
        print(f"{len(broken)} regression tests not passing, e.g. {broken[:3]}", file=sys.stderr)
        print("0")
        return
    passed = sum(outcomes.get(key(t)) == "passed" for t in f2p)
    reward = passed / len(f2p) if f2p else 0.0
    print(f"feature tests passing: {passed}/{len(f2p)}", file=sys.stderr)
    print(round(reward, 4) if reward not in (0.0, 1.0) else int(reward))


if __name__ == "__main__":
    main(*sys.argv[1:4])
