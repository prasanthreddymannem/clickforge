import pytest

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
        "Examples:\n"
        "  $ sync --n 3\n"
        "\n"
        "  Sync ten files at once.\n"
        "  $ sync --n 10\n"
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
    assert "  $ sync\n" in out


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
    assert "  $ tool deploy --force\n" in out
