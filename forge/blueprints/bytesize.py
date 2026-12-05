from ..blueprint import Blueprint, Edit, Mutant, TaskSpec

IMPL = '''

class ByteSize(ParamType[int]):
    """Parse a data size such as ``512``, ``10MB`` or ``1.5GiB`` into bytes.

    Decimal units (``kB``, ``MB``, ``GB``, ``TB``) are powers of 1000 and
    binary units (``KiB``, ``MiB``, ``GiB``, ``TiB``) are powers of 1024.
    With ``binary=True`` the decimal spellings are interpreted as powers of
    1024 as well (the convention used by many operating systems).
    """

    name = "bytesize"
    _DECIMAL = {"": 1, "b": 1, "kb": 10**3, "mb": 10**6, "gb": 10**9, "tb": 10**12}
    _BINARY = {"kib": 2**10, "mib": 2**20, "gib": 2**30, "tib": 2**40}

    def __init__(self, binary=False, max=None):
        self.binary = binary
        self.max = max

    def convert(self, value, param, ctx):
        import re as _re

        if isinstance(value, int) and not isinstance(value, bool):
            size = value
        else:
            text = str(value).strip()
            m = _re.fullmatch(r"(\\d+(?:\\.\\d+)?)\\s*([a-zA-Z]*)", text)
            unit = m.group(2).lower() if m else None
            if unit == "k":
                unit = "kb"
            if m is None or (unit not in self._DECIMAL and unit not in self._BINARY):
                self.fail(
                    _("{value!r} is not a valid byte size.").format(value=value),
                    param,
                    ctx,
                )
            if unit in self._BINARY:
                factor = self._BINARY[unit]
            elif self.binary and unit not in ("", "b"):
                factor = 1024 ** ["kb", "mb", "gb", "tb"].index(unit) * 1024
            else:
                factor = self._DECIMAL[unit]
            raw = float(m.group(1)) * factor
            if raw != int(raw):
                self.fail(
                    _("{value!r} is not a whole number of bytes.").format(value=value),
                    param,
                    ctx,
                )
            size = int(raw)

        if self.max is not None and size > self.max:
            self.fail(
                _("{size} bytes exceeds the maximum of {max} bytes.").format(
                    size=size, max=self.max
                ),
                param,
                ctx,
            )
        return size

    def __repr__(self):
        return "ByteSize"
'''

TESTS = '''import pytest

import click
from click.testing import CliRunner


def _run(args, **kw):
    @click.command()
    @click.option("--size", type=click.ByteSize(**kw))
    def cli(size):
        click.echo(repr(size))

    return CliRunner().invoke(cli, args)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("0", 0),
        ("512", 512),
        ("512B", 512),
        ("1k", 1000),
        ("10kB", 10_000),
        ("10MB", 10_000_000),
        ("2GB", 2_000_000_000),
        ("1TB", 10**12),
        ("1KiB", 1024),
        ("1.5MiB", 1_572_864),
        ("4GiB", 4 * 2**30),
        ("1 TiB", 2**40),
        ("10mb", 10_000_000),
        ("1.5kB", 1500),
    ],
)
def test_bytesize_decimal_default(text, expected):
    result = _run(["--size", text])
    assert result.exit_code == 0, result.output
    assert int(result.output) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [("1kB", 1024), ("10MB", 10 * 2**20), ("1GB", 2**30), ("1MiB", 2**20), ("7", 7), ("3B", 3)],
)
def test_bytesize_binary_mode(text, expected):
    result = _run(["--size", text], binary=True)
    assert result.exit_code == 0, result.output
    assert int(result.output) == expected


@pytest.mark.parametrize("bad", ["", "MB", "10XB", "-1MB", "1.2.3MB", "ten", "5 M B"])
def test_bytesize_rejects(bad):
    result = _run(["--size", bad])
    assert result.exit_code == 2
    assert "is not a valid byte size." in result.output


def test_bytesize_fractional_bytes_rejected():
    result = _run(["--size", "1.5B"])
    assert result.exit_code == 2
    assert "'1.5B' is not a whole number of bytes." in result.output


def test_bytesize_max():
    assert _run(["--size", "1MB"], max=10**6).exit_code == 0
    result = _run(["--size", "1MiB"], max=10**6)
    assert result.exit_code == 2
    assert "1048576 bytes exceeds the maximum of 1000000 bytes." in result.output


def test_bytesize_int_passthrough_and_metavar():
    assert click.ByteSize().convert(42, None, None) == 42
    @click.command()
    @click.option("--size", type=click.ByteSize())
    def cli(size):
        pass
    assert "--size BYTESIZE" in CliRunner().invoke(cli, ["--help"]).output
'''

INSTRUCTION = """# Add a `click.ByteSize` parameter type

Tools that deal with files, caches and uploads need sizes like `--max-upload 10MB`
or `--cache 1.5GiB`. Add a new parameter type **`click.ByteSize`** that converts
such values to an `int` number of bytes.

## Requirements

1. `click.ByteSize` is importable from the top-level `click` package. Its
   `name` is `"bytesize"`, so the default metavar in help is `BYTESIZE`.
2. Input is a non-negative number (optionally with a decimal part), optionally
   followed by spaces and a unit. Units are case-insensitive:
   * no unit or `B`: bytes;
   * decimal units `k`/`kB` (10^3), `MB` (10^6), `GB` (10^9), `TB` (10^12);
   * binary units `KiB` (2^10), `MiB` (2^20), `GiB` (2^30), `TiB` (2^40).
3. Constructor argument `binary=False`. When `binary=True`, the **decimal**
   spellings `kB`/`k`, `MB`, `GB`, `TB` are interpreted as powers of 1024
   instead (so `10MB` is 10485760). Binary spellings and plain bytes are
   unaffected by this flag.
4. Invalid input (empty, unit without number, unknown unit, negative or
   malformed number, units split by spaces such as `5 M B`) fails with
   `'<value>' is not a valid byte size.`
5. If the computed size is not a whole number of bytes (e.g. `1.5B`), fail with
   `'<value>' is not a whole number of bytes.`
6. Optional `max` (int, inclusive). Larger sizes fail with
   `<size> bytes exceeds the maximum of <max> bytes.`
7. An `int` value passed programmatically is returned unchanged (subject to `max`).
"""


def build(v):
    return TaskSpec(
        task_id="click-bytesize-param-type",
        family="bytesize",
        title="Add a click.ByteSize parameter type",
        category="new-param-type",
        difficulty="medium",
        instruction=INSTRUCTION,
        edits=[
            Edit("src/click/types.py", "\n\nclass FileInfoDict(ParamTypeInfoDict):", IMPL, mode="before"),
            Edit("src/click/__init__.py", "from .types import BOOL as BOOL\n",
                 "from .types import ByteSize as ByteSize\n"),
        ],
        test_module="test_forge_bytesize.py",
        test_code=TESTS,
        novelty_terms=["class ByteSize", "not a valid byte size"],
        mutants=[
            Mutant("src/click/types.py", '"mib": 2**20', '"mib": 10**6', "MiB treated as decimal"),
            Mutant("src/click/types.py", "elif self.binary and unit not in (\"\", \"b\"):",
                   "elif False:", "binary flag ignored"),
            Mutant("src/click/types.py", "if raw != int(raw):", "if False:", "fractional bytes silently truncated"),
            Mutant("src/click/types.py", "if self.max is not None and size > self.max:",
                   "if self.max is not None and size >= self.max:", "max not inclusive"),
        ],
        touched_api=["click.ByteSize"],
    )


BLUEPRINT = Blueprint("bytesize", "new-param-type", [{}], build)
