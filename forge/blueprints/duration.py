from ..blueprint import Blueprint, Edit, Mutant, TaskSpec

IMPL = '''

class Duration(ParamType["datetime.timedelta"]):
    """Parse a human-friendly time span into a :class:`datetime.timedelta`.

    Accepted forms: one or more ``<number><unit>`` components with units
    ``d``, ``h``, ``m``, ``s`` and ``ms`` (e.g. ``1h30m``, ``2d``, ``1.5h``,
    ``250ms``), or a bare number meaning seconds. Each unit may appear at
    most once and units must be written from largest to smallest.

    :param min: Smallest accepted duration (inclusive).
    :param max: Largest accepted duration (inclusive).
    """

    name = "duration"
    _UNITS = (("d", 86400.0), ("h", 3600.0), ("m", 60.0), ("s", 1.0), ("ms", 0.001))

    def __init__(self, min=None, max=None):
        import datetime as _dt

        for bound in (min, max):
            if bound is not None and not isinstance(bound, _dt.timedelta):
                raise TypeError("'min' and 'max' must be datetime.timedelta or None.")
        self.min = min
        self.max = max

    def convert(self, value, param, ctx):
        import datetime as _dt
        import re as _re

        if isinstance(value, _dt.timedelta):
            td = value
        else:
            text = str(value).strip().lower().replace(" ", "")
            seconds = None
            if _re.fullmatch(r"\\d+(\\.\\d+)?", text):
                seconds = float(text)
            elif text:
                pos = 0
                last = -1
                total = 0.0
                for m in _re.finditer(r"(\\d+(?:\\.\\d+)?)(ms|d|h|m|s)", text):
                    if m.start() != pos:
                        break
                    order = [u for u, _ in self._UNITS].index(m.group(2))
                    if order <= last:
                        break
                    last = order
                    total += float(m.group(1)) * self._UNITS[order][1]
                    pos = m.end()
                if pos == len(text):
                    seconds = total
            if seconds is None:
                self.fail(
                    _("{value!r} is not a valid duration.").format(value=value),
                    param,
                    ctx,
                )
            td = _dt.timedelta(seconds=seconds)

        if self.min is not None and td < self.min:
            self.fail(
                _("{value} is shorter than the minimum of {min}.").format(
                    value=td, min=self.min
                ),
                param,
                ctx,
            )
        if self.max is not None and td > self.max:
            self.fail(
                _("{value} is longer than the maximum of {max}.").format(
                    value=td, max=self.max
                ),
                param,
                ctx,
            )
        return td

    def __repr__(self):
        return "Duration"
'''

TESTS = '''import datetime as dt

import pytest

import click
from click.testing import CliRunner


def _cli(**kw):
    @click.command()
    @click.option("--wait", type=click.Duration(**kw))
    def cli(wait):
        click.echo(repr(wait.total_seconds()) if wait is not None else "none")

    return cli


@pytest.mark.parametrize(
    ("text", "seconds"),
    [
        ("90", 90.0),
        ("1.5", 1.5),
        ("45s", 45.0),
        ("2m", 120.0),
        ("1h30m", 5400.0),
        ("1.5h", 5400.0),
        ("2d", 172800.0),
        ("1d2h3m4s", 93784.0),
        ("250ms", 0.25),
        ("1m30s500ms", 90.5),
        (" 1H 30M ", 5400.0),
    ],
)
def test_duration_parses(text, seconds):
    result = CliRunner().invoke(_cli(), ["--wait", text])
    assert result.exit_code == 0, result.output
    assert float(result.output.strip()) == pytest.approx(seconds)


def test_duration_returns_timedelta():
    assert click.Duration().convert("1h", None, None) == dt.timedelta(hours=1)
    td = dt.timedelta(minutes=5)
    assert click.Duration().convert(td, None, None) == td


@pytest.mark.parametrize("bad", ["", "abc", "10x", "1h1h", "30m1h", "h", "1.5.2s", "-5s", "1h 30"])
def test_duration_rejects(bad):
    result = CliRunner().invoke(_cli(), ["--wait", bad])
    assert result.exit_code == 2
    assert "is not a valid duration." in result.output


def test_duration_bounds():
    cli = _cli(min=dt.timedelta(seconds=10), max=dt.timedelta(hours=1))
    ok = CliRunner().invoke(cli, ["--wait", "10s"])
    assert ok.exit_code == 0 and float(ok.output) == 10.0
    edge = CliRunner().invoke(cli, ["--wait", "1h"])
    assert edge.exit_code == 0
    short = CliRunner().invoke(cli, ["--wait", "9s"])
    assert short.exit_code == 2
    assert "0:00:09 is shorter than the minimum of 0:00:10." in short.output
    long = CliRunner().invoke(cli, ["--wait", "61m"])
    assert long.exit_code == 2
    assert "1:01:00 is longer than the maximum of 1:00:00." in long.output


def test_duration_bound_type_checked():
    with pytest.raises(TypeError):
        click.Duration(min=5)


def test_duration_metavar_and_name():
    assert click.Duration.name == "duration"
    result = CliRunner().invoke(_cli(), ["--help"])
    assert "--wait DURATION" in result.output
'''

INSTRUCTION = """# Add a `click.Duration` parameter type

Command-line tools often take time spans (`--timeout 1h30m`, `--retry-after 250ms`).
Add a new parameter type **`click.Duration`** that converts such strings into
`datetime.timedelta` objects.

## Requirements

1. `click.Duration` must be importable from the top-level `click` package and be
   usable as `type=click.Duration(...)` on options and arguments. Its `name`
   attribute is `"duration"`, so the default metavar shown in help is `DURATION`.
2. Accepted input (case-insensitive; spaces anywhere are ignored):
   * a bare non-negative number such as `90` or `1.5`, meaning seconds;
   * one or more `<number><unit>` components, where the number may have a
     decimal part and the unit is one of `d`, `h`, `m`, `s`, `ms`
     (e.g. `45s`, `1h30m`, `1.5h`, `1d2h3m4s`, `250ms`, `1m30s500ms`).
   * Each unit may appear **at most once**, and units must be written from the
     **largest to the smallest** (`30m1h` and `1h1h` are invalid).
3. Anything else is rejected: an empty string, an unknown unit (`10x`), a unit
   without a number (`h`), a negative value (`-5s`), a malformed number
   (`1.5.2s`) or a trailing number without a unit (`1h 30`, which is `1h30`
   once spaces are removed). The usage error message must be
   `'<value>' is not a valid duration.` where `<value>` is the original input
   shown with `repr()`, like other click types do.
4. If the value is already a `datetime.timedelta`, it is returned unchanged
   (still subject to bounds).
5. Optional keyword arguments `min` and `max` (each a `datetime.timedelta` or
   `None`, both inclusive). Passing any other type raises `TypeError` when the
   type is constructed. Out-of-range values fail with:
   * `<value> is shorter than the minimum of <min>.`
   * `<value> is longer than the maximum of <max>.`
   where values are formatted with `str()` of the `timedelta` (e.g. `0:00:09`).
6. Do not change the behaviour of any existing parameter type.
"""


def build(v):
    return TaskSpec(
        task_id="click-duration-param-type",
        family="duration",
        title="Add a click.Duration parameter type",
        category="new-param-type",
        difficulty="medium",
        instruction=INSTRUCTION,
        edits=[
            Edit("src/click/types.py", "\n\nclass FileInfoDict(ParamTypeInfoDict):", IMPL, mode="before"),
            Edit("src/click/__init__.py", "from .types import DateTime as DateTime\n",
                 "from .types import Duration as Duration\n"),
        ],
        test_module="test_forge_duration.py",
        test_code=TESTS,
        novelty_terms=["class Duration", "is not a valid duration"],
        mutants=[
            Mutant("src/click/types.py", 'if order <= last:', 'if order < last:', "allows repeated units"),
            Mutant("src/click/types.py", '("ms", 0.001)', '("ms", 0.01)', "wrong millisecond factor"),
            Mutant("src/click/types.py", "if self.min is not None and td < self.min:",
                   "if self.min is not None and td <= self.min:", "min bound not inclusive"),
            Mutant("src/click/types.py", 'text = str(value).strip().lower().replace(" ", "")',
                   'text = str(value).strip().replace(" ", "")', "case-sensitive units"),
        ],
        touched_api=["click.Duration"],
    )


BLUEPRINT = Blueprint("duration", "new-param-type", [{}], build)
