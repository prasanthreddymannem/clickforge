import pytest

import click
from click.testing import CliRunner


def make_cli(**extra):
    @click.command()
    @click.option("--json", "as_json", is_flag=True, exclusive_with=("as_xml", "as_csv"))
    @click.option("--xml", "as_xml", is_flag=True)
    @click.option("--csv", "as_csv", is_flag=True, **extra)
    @click.option("--name", default="x")
    def cli(as_json, as_xml, as_csv, name):
        click.echo(f"json={as_json} xml={as_xml} csv={as_csv} name={name}")

    return cli


def test_single_option_ok():
    r = CliRunner().invoke(make_cli(), ["--json"])
    assert r.exit_code == 0
    assert "json=True xml=False csv=False" in r.output


def test_no_options_ok():
    assert CliRunner().invoke(make_cli(), []).exit_code == 0


@pytest.mark.parametrize(
    ("args", "msg"),
    [
        (["--json", "--xml"], "Option '--json' cannot be used together with '--xml'."),
        (["--xml", "--json"], "Option '--json' cannot be used together with '--xml'."),
        (["--csv", "--json"], "Option '--json' cannot be used together with '--csv'."),
    ],
)
def test_conflict_fails(args, msg):
    r = CliRunner().invoke(make_cli(), args)
    assert r.exit_code == 2
    assert msg in r.output


def test_declared_on_one_side_only_is_symmetric():
    @click.command()
    @click.option("--a", is_flag=True)
    @click.option("--b", is_flag=True, exclusive_with="a")
    def cli(a, b):
        pass

    r = CliRunner().invoke(cli, ["--a", "--b"])
    assert r.exit_code == 2
    assert "Option '--a' cannot be used together with '--b'." in r.output


def test_unrelated_pair_allowed():
    r = CliRunner().invoke(make_cli(), ["--xml", "--csv"])
    assert r.exit_code == 0


def test_defaults_do_not_conflict():
    @click.command()
    @click.option("--host", default="localhost", exclusive_with=("socket",))
    @click.option("--socket", default="/tmp/s")
    def cli(host, socket):
        click.echo("ok")

    assert CliRunner().invoke(cli, []).output == "ok\n"
    assert CliRunner().invoke(cli, ["--socket", "/x"]).exit_code == 0
    assert CliRunner().invoke(cli, ["--host", "h", "--socket", "/x"]).exit_code == 2


def test_environment_counts_as_explicit():
    @click.command()
    @click.option("--host", envvar="APP_HOST", exclusive_with="socket")
    @click.option("--socket")
    def cli(host, socket):
        pass

    r = CliRunner().invoke(cli, ["--socket", "/x"], env={"APP_HOST": "h"})
    assert r.exit_code == 2
    assert "cannot be used together with" in r.output


def test_unknown_name_raises_type_error():
    @click.command()
    @click.option("--a", is_flag=True, exclusive_with=("nope",))
    def cli(a):
        pass

    r = CliRunner().invoke(cli, ["--a"])
    assert isinstance(r.exception, TypeError)
