import datetime as dt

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
