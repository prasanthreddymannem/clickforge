from ..blueprint import Blueprint, Edit, Mutant, TaskSpec

SIG_OLD = (
    "        hidden: bool = False,\n"
    "        deprecated: bool | str = False,\n"
    "    ) -> None:\n"
    "        #: the name the command thinks it has."
)
SIG_NEW = (
    "        hidden: bool = False,\n"
    "        deprecated: bool | str = False,\n"
    "        examples: cabc.Sequence[str | tuple[str, str]] | None = None,\n"
    "    ) -> None:\n"
    "        normalized_examples: list[tuple[str, str | None]] = []\n"
    "        for example in examples or ():\n"
    "            if isinstance(example, str):\n"
    "                normalized_examples.append((example, None))\n"
    "            elif isinstance(example, tuple) and len(example) == 2:\n"
    "                normalized_examples.append((example[0], example[1]))\n"
    "            else:\n"
    "                raise TypeError(\n"
    "                    \"Each example must be a string or a (command, description) tuple.\"\n"
    "                )\n"
    "        #: Usage examples shown in an \"Examples\" help section.\n"
    "        self.examples: list[tuple[str, str | None]] = normalized_examples\n"
    "        #: the name the command thinks it has."
)

FMT_OLD = (
    "        self.format_options(ctx, formatter)\n"
    "        self.format_epilog(ctx, formatter)\n"
)
FMT_NEW = (
    "        self.format_options(ctx, formatter)\n"
    "        self.format_examples(ctx, formatter)\n"
    "        self.format_epilog(ctx, formatter)\n"
)

METHOD_ANCHOR = "    def format_epilog(self, ctx: Context, formatter: HelpFormatter) -> None:\n"
METHOD = '''    def format_examples(self, ctx: Context, formatter: HelpFormatter) -> None:
        """Writes the usage examples into the formatter if there are any."""
        if not self.examples:
            return

        prog = ctx.command_path
        with formatter.section(_("Examples")):
            for i, (command, description) in enumerate(self.examples):
                if i:
                    formatter.write("\\n")
                if description:
                    formatter.write_text(description)
                formatter.write_text(f"$ {prog} {command}".rstrip())

'''

TESTS = '''import pytest

import click
from click.testing import CliRunner


def make_cli(examples):
    @click.command(examples=examples, epilog="See the docs.")
    @click.option("--n", default=1)
    def sync(n):
        """Synchronise files."""

    return sync


def help_of(cmd, args=("--help",)):
    return CliRunner().invoke(cmd, list(args), prog_name="sync").output


def test_examples_section_rendering():
    out = help_of(make_cli(["--n 3", ("--n 10", "Sync ten files at once.")]))
    expected = (
        "Examples:\\n"
        "  $ sync --n 3\\n"
        "\\n"
        "  Sync ten files at once.\\n"
        "  $ sync --n 10\\n"
    )
    assert expected in out


def test_examples_between_options_and_epilog():
    out = help_of(make_cli(["--n 3"]))
    assert out.index("Options:") < out.index("Examples:") < out.index("See the docs.")


def test_no_examples_no_section():
    out = help_of(make_cli(None))
    assert "Examples" not in out
    assert help_of(make_cli([])) == out


def test_empty_command_string_uses_program_only():
    out = help_of(make_cli([""]))
    assert "  $ sync\\n" in out


def test_examples_attribute_normalized():
    cmd = make_cli(["a", ("b", "desc")])
    assert cmd.examples == [("a", None), ("b", "desc")]
    assert click.Command("x").examples == []


def test_invalid_example_type():
    assert click.Command("x", examples=["ok"]).examples == [("ok", None)]
    with pytest.raises(TypeError, match="Each example must be a string or a"):
        click.Command("x", examples=[42])
    with pytest.raises(TypeError, match="Each example must be a string or a"):
        click.Command("x", examples=[("a", "b", "c")])


def test_subcommand_examples_use_full_command_path():
    @click.group()
    def tool():
        pass

    @tool.command(examples=["--force"])
    def deploy():
        pass

    out = CliRunner().invoke(tool, ["deploy", "--help"], prog_name="tool").output
    assert "  $ tool deploy --force\\n" in out
'''

INSTRUCTION = """# Add an "Examples" section to command help pages

Good CLIs show runnable examples in `--help`. Add first-class support for
usage examples to `click.Command`.

## Requirements

1. `click.Command` (and the `@click.command` / `@group.command` decorators)
   accepts a new keyword argument `examples`: `None` (default) or a sequence
   whose items are either
   * a string: the arguments to show after the program name, or
   * a 2-tuple `(arguments, description)`.
   Any other item raises `TypeError` at construction with the message
   `Each example must be a string or a (command, description) tuple.`
2. Examples are stored in the attribute `examples` as a list of
   `(arguments, description_or_None)` tuples (`[]` when not given).
3. Add a method `Command.format_examples(ctx, formatter)` and call it from
   `format_help` **after** the options section and **before** the epilog.
4. If there are examples, the help page contains a section titled
   `Examples:` (using the formatter's normal section indentation). Each
   example is rendered as:
   * the description on its own line, if present;
   * then the line `$ <command path> <arguments>`, where `<command path>` is
     `ctx.command_path` (so subcommands show the full path, e.g.
     `$ tool deploy --force`). If `<arguments>` is empty, the line is just
     `$ <command path>` with no trailing space.
   * consecutive examples are separated by one blank line.
5. With no examples, help output is byte-for-byte unchanged and no
   `Examples` heading is printed.
6. `to_info_dict()` output must not change.
"""


def build(v):
    return TaskSpec(
        task_id="click-help-examples-section",
        family="examples",
        title="Examples section in command help",
        category="help-formatting",
        difficulty="medium",
        instruction=INSTRUCTION,
        edits=[
            Edit("src/click/core.py", SIG_OLD, SIG_NEW, mode="replace"),
            Edit("src/click/core.py", FMT_OLD, FMT_NEW, mode="replace"),
            Edit("src/click/core.py", METHOD_ANCHOR, METHOD, mode="before"),
        ],
        test_module="test_forge_examples.py",
        test_code=TESTS,
        novelty_terms=["format_examples", "self.examples"],
        mutants=[
            Mutant("src/click/core.py",
                   '                if description:\n                    formatter.write_text(description)\n                formatter.write_text(f"$ {prog} {command}".rstrip())',
                   '                formatter.write_text(f"$ {prog} {command}".rstrip())\n                if description:\n                    formatter.write_text(description)',
                   "description printed after the command"),
            Mutant("src/click/core.py", "        prog = ctx.command_path\n", "        prog = ctx.info_name\n", "subcommand path lost"),
            Mutant("src/click/core.py", "                if i:\n                    formatter.write(\"\\n\")\n", "", "no blank line between examples"),
            Mutant("src/click/core.py", "        self.format_options(ctx, formatter)\n        self.format_examples(ctx, formatter)\n        self.format_epilog(ctx, formatter)\n",
                   "        self.format_examples(ctx, formatter)\n        self.format_options(ctx, formatter)\n        self.format_epilog(ctx, formatter)\n",
                   "section in wrong place"),
        ],
        touched_api=["click.Command(examples=...)", "click.Command.format_examples"],
    )


BLUEPRINT = Blueprint("examples", "help-formatting", [{}], build)
