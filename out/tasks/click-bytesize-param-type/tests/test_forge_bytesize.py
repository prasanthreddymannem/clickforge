import pytest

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
