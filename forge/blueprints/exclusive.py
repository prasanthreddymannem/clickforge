from ..blueprint import Blueprint, Edit, Mutant, TaskSpec

OPTION_INIT_SIG = (
    "        deprecated: bool | str = False,\n"
    "        **attrs: t.Any,\n"
    "    ) -> None:\n"
    "        super().__init__(\n"
    "            param_decls,\n"
    "            type=type,\n"
)
OPTION_INIT_NEW = (
    "        deprecated: bool | str = False,\n"
    "        exclusive_with: cabc.Sequence[str] = (),\n"
    "        **attrs: t.Any,\n"
    "    ) -> None:\n"
    "        if isinstance(exclusive_with, str):\n"
    "            exclusive_with = (exclusive_with,)\n"
    "        #: Names of other parameters that may not be given together with this one.\n"
    "        self.exclusive_with: tuple[str, ...] = tuple(exclusive_with)\n"
    "        super().__init__(\n"
    "            param_decls,\n"
    "            type=type,\n"
)

CHECK_ANCHOR = (
    "        for name, value in ctx.params.items():\n"
    "            if value is UNSET:\n"
    "                ctx.params[name] = None\n"
)
CHECK = '''
        self._check_exclusive_options(ctx)
'''

METHOD_ANCHOR = "    def invoke(self, ctx: Context) -> t.Any:\n        \"\"\"Given a context, this invokes the attached callback (if it exists)\n"
METHOD = '''    def _check_exclusive_options(self, ctx: Context) -> None:
        """Fail if two mutually exclusive options were both given explicitly."""
        if ctx.resilient_parsing:
            return
        params = {p.name: p for p in self.get_params(ctx) if p.name}
        explicit = (ParameterSource.COMMANDLINE, ParameterSource.ENVIRONMENT, ParameterSource.PROMPT)
        reported: set[frozenset[str]] = set()
        for param in self.get_params(ctx):
            for other_name in getattr(param, "exclusive_with", ()):
                if other_name not in params:
                    raise TypeError(
                        f"{param.name!r} is exclusive with unknown parameter {other_name!r}."
                    )
                pair = frozenset((param.name, other_name))
                if pair in reported:
                    continue
                if (
                    ctx.get_parameter_source(param.name) in explicit  # type: ignore[arg-type]
                    and ctx.get_parameter_source(other_name) in explicit
                ):
                    reported.add(pair)
                    first = params[other_name]
                    a, b = sorted(
                        (param, first),
                        key=lambda p: self.get_params(ctx).index(p),
                    )
                    ctx.fail(
                        _("Option {a!r} cannot be used together with {b!r}.").format(
                            a=a.opts[0], b=b.opts[0]
                        )
                    )

'''

TESTS = '''import pytest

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

    assert CliRunner().invoke(cli, []).output == "ok\\n"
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
'''

INSTRUCTION = """# Support mutually exclusive options with `exclusive_with`

Many CLIs offer alternatives that must not be combined (`--json` vs `--xml`,
`--host` vs `--socket`). Today every click user re-implements this check by
hand. Add first-class support to `click.Option`.

## Requirements

1. `click.Option` (and therefore `@click.option(...)`) accepts a new keyword
   argument `exclusive_with`: a sequence of **parameter names** (the Python
   names, e.g. `"as_xml"`), or a single string. It is stored on the option as
   a tuple in the attribute `exclusive_with` (default `()`).
2. After all parameters of a command are parsed, if an option and any
   parameter listed in its `exclusive_with` were **both explicitly provided**,
   the command fails with a usage error (exit code 2):
   `Option '<first>' cannot be used together with '<second>'.`
   * "Explicitly provided" means the value came from the command line, an
     environment variable or a prompt. Defaults never cause a conflict.
   * `<first>`/`<second>` are the first declared flag of each option (e.g.
     `--json`), ordered by the order in which the parameters are declared on
     the command (not the order the user typed them).
   * Exclusivity is symmetric: declaring it on one of the two options is enough.
   * Report only the first conflicting pair.
3. If `exclusive_with` names a parameter that does not exist on the command,
   raise `TypeError` when the command is invoked.
4. No checks are performed during resilient parsing (shell completion).
5. Existing behaviour, help output and `to_info_dict()` output of options must
   not change.
"""


def build(v):
    return TaskSpec(
        task_id="click-option-exclusive-with",
        family="exclusive",
        title="Mutually exclusive options via exclusive_with",
        category="param-interaction",
        difficulty="hard",
        instruction=INSTRUCTION,
        edits=[
            Edit("src/click/core.py", OPTION_INIT_SIG, OPTION_INIT_NEW, mode="replace"),
            Edit("src/click/core.py", CHECK_ANCHOR, CHECK),
            Edit("src/click/core.py", METHOD_ANCHOR, METHOD, mode="before"),
        ],
        test_module="test_forge_exclusive.py",
        test_code=TESTS,
        novelty_terms=["exclusive_with", "cannot be used together with"],
        mutants=[
            Mutant("src/click/core.py",
                   "explicit = (ParameterSource.COMMANDLINE, ParameterSource.ENVIRONMENT, ParameterSource.PROMPT)",
                   "explicit = (ParameterSource.COMMANDLINE, ParameterSource.ENVIRONMENT, ParameterSource.PROMPT, ParameterSource.DEFAULT)",
                   "defaults counted as explicit"),
            Mutant("src/click/core.py", "(param, first),", "(first, param),\n                        reverse=True,", "wrong order in message"),
            Mutant("src/click/core.py", "        self._check_exclusive_options(ctx)\n", "\n", "check never runs"),
            Mutant("src/click/core.py",
                   "                if other_name not in params:\n                    raise TypeError(",
                   "                if other_name not in params:\n                    continue\n                    raise TypeError(",
                   "unknown names silently ignored"),
        ],
        touched_api=["click.Option(exclusive_with=...)"],
    )


BLUEPRINT = Blueprint("exclusive", "param-interaction", [{}], build)
