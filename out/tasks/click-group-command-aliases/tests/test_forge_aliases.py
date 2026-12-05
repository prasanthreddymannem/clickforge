import pytest

import click
from click.testing import CliRunner


def make_group():
    @click.group()
    def cli():
        pass

    @cli.command(aliases=["ls", "l"])
    def list():
        """List items."""
        click.echo("listing")

    @cli.command(aliases=("rm",))
    @click.argument("item")
    def remove(item):
        """Remove an item."""
        click.echo(f"removed {item}")

    @cli.command()
    def status():
        """Show status."""
        click.echo("status ok")

    return cli


@pytest.mark.parametrize("name", ["list", "ls", "l"])
def test_invoke_by_name_and_alias(name):
    r = CliRunner().invoke(make_group(), [name])
    assert r.exit_code == 0, r.output
    assert r.output == "listing\n"


def test_alias_passes_arguments():
    r = CliRunner().invoke(make_group(), ["rm", "apple"])
    assert r.output == "removed apple\n"


def test_aliases_attribute():
    group = make_group()
    assert group.commands["list"].aliases == ("ls", "l")
    assert group.commands["status"].aliases == ()
    assert click.Command("x").aliases == ()


def test_get_command_resolves_alias_to_same_object():
    group = make_group()
    ctx = click.Context(group)
    assert group.get_command(ctx, "rm") is group.commands["remove"]
    assert group.get_command(ctx, "nope") is None


def test_list_commands_unchanged():
    group = make_group()
    assert group.list_commands(click.Context(group)) == ["list", "remove", "status"]


def test_help_shows_aliases():
    out = CliRunner().invoke(make_group(), ["--help"]).output
    assert "list (ls, l)" in out
    assert "remove (rm)" in out
    lines = [ln.strip() for ln in out.splitlines()]
    assert any(ln.startswith("status") and "(" not in ln.split("Show")[0] for ln in lines)


def test_unknown_alias_errors_like_unknown_command():
    r = CliRunner().invoke(make_group(), ["lx"])
    assert r.exit_code == 2
    assert "No such command 'lx'" in r.output


def test_alias_conflicts_raise():
    group = make_group()
    with pytest.raises(ValueError):
        group.add_command(click.Command("other", aliases=["ls"]))
    with pytest.raises(ValueError):
        group.add_command(click.Command("ls"))
    with pytest.raises(ValueError):
        group.add_command(click.Command("new", aliases=["status"]))
    with pytest.raises(ValueError):
        group.add_command(click.Command("same", aliases=["same"]))
