import os

import pytest

import click
from click.testing import CliRunner


def run(args, **kw):
    @click.command()
    @click.argument("src", type=click.Path(**kw))
    def cli(src):
        click.echo(f"ok {src}")

    return CliRunner().invoke(cli, args)


@pytest.mark.parametrize("name", ["data.csv", "DATA.CSV", "report.json", "a.b.csv", "dir/x.Json"])
def test_allowed_extensions(name):
    r = run([name], extensions=[".csv", "json"])
    assert r.exit_code == 0, r.output


@pytest.mark.parametrize("name", ["data.txt", "csv", "datacsv", "data.csv.bak", ".csv"])
def test_rejected_extensions(name):
    r = run([name], extensions=[".csv", "json"])
    assert r.exit_code == 2
    assert "must have one of the extensions: .csv, .json." in r.output


def test_message_format():
    r = run(["notes.md"], extensions="txt")
    assert "Path 'notes.md' must have one of the extensions: .txt." in r.output


def test_checked_before_existence(tmp_path):
    r = run([str(tmp_path / "missing.txt")], extensions=[".csv"], exists=True)
    assert r.exit_code == 2
    assert "must have one of the extensions" in r.output


def test_existing_file_ok(tmp_path):
    p = tmp_path / "in.csv"
    p.write_text("a,b", encoding="utf-8")
    assert run([str(p)], extensions=[".csv"], exists=True).exit_code == 0


def test_directories_are_not_checked(tmp_path):
    assert run([str(tmp_path)], extensions=[".csv"]).exit_code == 0


def test_dash_allowed():
    assert run(["-"], extensions=[".csv"], allow_dash=True).exit_code == 0


def test_attribute_normalized():
    assert click.Path(extensions=["CSV", ".Json"]).extensions == (".csv", ".json")
    assert click.Path().extensions is None
    with pytest.raises(ValueError):
        click.Path(extensions=[""])


def test_no_extensions_means_no_check():
    assert click.Path(exists=False).extensions is None
    assert run(["anything.xyz"]).exit_code == 0
