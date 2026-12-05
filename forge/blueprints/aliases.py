from ..blueprint import Blueprint, Edit, Mutant, TaskSpec

CMD_SIG_OLD = (
    "        hidden: bool = False,\n"
    "        deprecated: bool | str = False,\n"
    "    ) -> None:\n"
    "        #: the name the command thinks it has."
)
CMD_SIG_NEW = (
    "        hidden: bool = False,\n"
    "        deprecated: bool | str = False,\n"
    "        aliases: cabc.Sequence[str] | None = None,\n"
    "    ) -> None:\n"
    "        #: Alternative names under which a :class:`Group` also finds this command.\n"
    "        self.aliases: tuple[str, ...] = tuple(aliases or ())\n"
    "        #: the name the command thinks it has."
)

ADD_OLD = (
    "        _check_nested_chain(self, name, cmd, register=True)\n"
    "        self.commands[name] = cmd\n"
)
ADD_NEW = (
    "        _check_nested_chain(self, name, cmd, register=True)\n"
    "        for alias in getattr(cmd, \"aliases\", ()):\n"
    "            if alias == name:\n"
    "                raise ValueError(f\"Command {name!r} cannot use its own name as an alias.\")\n"
    "            if alias in self.commands:\n"
    "                raise ValueError(\n"
    "                    f\"Alias {alias!r} of command {name!r} conflicts with an existing command.\"\n"
    "                )\n"
    "            for other_name, other in self.commands.items():\n"
    "                if alias in getattr(other, \"aliases\", ()):\n"
    "                    raise ValueError(\n"
    "                        f\"Alias {alias!r} of command {name!r} is already used by {other_name!r}.\"\n"
    "                    )\n"
    "        if any(name in getattr(c, \"aliases\", ()) for c in self.commands.values()):\n"
    "            raise ValueError(f\"Command name {name!r} conflicts with an existing alias.\")\n"
    "        self.commands[name] = cmd\n"
)

GET_OLD = (
    "        object if it exists or returns ``None``.\n"
    "        \"\"\"\n"
    "        return self.commands.get(cmd_name)\n"
)
GET_NEW = (
    "        object if it exists or returns ``None``.\n"
    "        \"\"\"\n"
    "        cmd = self.commands.get(cmd_name)\n"
    "        if cmd is not None:\n"
    "            return cmd\n"
    "        for candidate in self.commands.values():\n"
    "            if cmd_name in getattr(candidate, \"aliases\", ()):\n"
    "                return candidate\n"
    "        return None\n"
)

FMT_OLD = (
    "            rows = []\n"
    "            for subcommand, cmd in commands:\n"
    "                help = cmd.get_short_help_str(limit)\n"
    "                rows.append((subcommand, help))\n"
)
FMT_NEW = (
    "            rows = []\n"
    "            for subcommand, cmd in commands:\n"
    "                help = cmd.get_short_help_str(limit)\n"
    "                aliases = getattr(cmd, \"aliases\", ())\n"
    "                if aliases:\n"
    "                    subcommand = f\"{subcommand} ({', '.join(aliases)})\"\n"
    "                rows.append((subcommand, help))\n"
)

TESTS = '''import pytest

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
    assert r.output == "listing\\n"


def test_alias_passes_arguments():
    r = CliRunner().invoke(make_group(), ["rm", "apple"])
    assert r.output == "removed apple\\n"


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
'''

INSTRUCTION = """# Add command aliases to click groups

Users love short forms like `git co` or `kubectl rm`. Add alias support so a
subcommand can be invoked under alternative names.

## Requirements

1. `click.Command` accepts a new keyword argument `aliases` (a sequence of
   strings, default `None`), stored as a tuple in the attribute `aliases`
   (`()` when not given). It works through the decorators, e.g.
   `@group.command(aliases=["ls", "l"])`.
2. `Group.get_command(ctx, name)` returns the command registered under `name`;
   if there is none, it returns the command that lists `name` among its
   aliases (the same object), otherwise `None`. Invoking a group with an alias
   therefore runs that command with its arguments. Unknown names keep the
   existing `No such command` error.
3. `Group.list_commands()` is unchanged: it lists primary names only.
4. In a group's help page, the commands section shows a command's aliases
   after its name in parentheses, comma-separated in declaration order, e.g.
   `list (ls, l)`. Commands without aliases are shown exactly as before.
5. `Group.add_command()` raises `ValueError` when:
   * an alias equals the command's own name;
   * an alias equals the name of an already registered command;
   * an alias is already used as an alias by another registered command;
   * the new command's name equals an alias of an already registered command.
6. `to_info_dict()` output must not change.
"""


def build(v):
    return TaskSpec(
        task_id="click-group-command-aliases",
        family="aliases",
        title="Command aliases for click groups",
        category="command-dispatch",
        difficulty="hard",
        instruction=INSTRUCTION,
        edits=[
            Edit("src/click/core.py", CMD_SIG_OLD, CMD_SIG_NEW, mode="replace"),
            Edit("src/click/core.py", ADD_OLD, ADD_NEW, mode="replace"),
            Edit("src/click/core.py", GET_OLD, GET_NEW, mode="replace"),
            Edit("src/click/core.py", FMT_OLD, FMT_NEW, mode="replace"),
        ],
        test_module="test_forge_aliases.py",
        test_code=TESTS,
        novelty_terms=["aliases", "conflicts with an existing alias"],
        mutants=[
            Mutant("src/click/core.py", "            if cmd_name in getattr(candidate, \"aliases\", ()):\n                return candidate\n",
                   "            if cmd_name in getattr(candidate, \"aliases\", ()):\n                return None\n", "aliases not resolved"),
            Mutant("src/click/core.py", "subcommand = f\"{subcommand} ({', '.join(aliases)})\"",
                   "subcommand = f\"{subcommand} ({','.join(aliases)})\"", "help formatting wrong"),
            Mutant("src/click/core.py", "            if alias in self.commands:\n                raise ValueError(",
                   "            if False:\n                raise ValueError(", "alias/command collision not detected"),
            Mutant("src/click/core.py", "self.aliases: tuple[str, ...] = tuple(aliases or ())",
                   "self.aliases: tuple[str, ...] = tuple(sorted(aliases or ()))", "alias order not preserved"),
        ],
        touched_api=["click.Command(aliases=...)", "click.Group.get_command", "click.Group.add_command"],
    )


BLUEPRINT = Blueprint("aliases", "command-dispatch", [{}], build)
