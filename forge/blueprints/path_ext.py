from ..blueprint import Blueprint, Edit, Mutant, TaskSpec

SIG_OLD = (
    "        path_type: type[_PathT_co] | None = None,\n"
    "        executable: bool = False,\n"
    "    ) -> None:\n"
    "        self.exists = exists\n"
)
SIG_NEW = (
    "        path_type: type[_PathT_co] | None = None,\n"
    "        executable: bool = False,\n"
    "        extensions: cabc.Sequence[str] | None = None,\n"
    "    ) -> None:\n"
    "        if extensions is not None:\n"
    "            if isinstance(extensions, str):\n"
    "                extensions = (extensions,)\n"
    "            normalized = []\n"
    "            for ext in extensions:\n"
    "                if not ext:\n"
    "                    raise ValueError(\"Extensions must be non-empty strings.\")\n"
    "                ext = ext.lower()\n"
    "                normalized.append(ext if ext.startswith(\".\") else f\".{ext}\")\n"
    "            extensions = tuple(normalized)\n"
    "        #: Allowed file name suffixes (lower-case, with leading dot) or ``None``.\n"
    "        self.extensions: tuple[str, ...] | None = extensions\n"
    "        self.exists = exists\n"
)

CHECK_OLD = (
    "        if not is_dash:\n"
    "            if self.resolve_path:\n"
    "                rv = os.path.realpath(rv)\n"
)
CHECK_NEW = (
    "        if not is_dash:\n"
    "            if self.extensions is not None:\n"
    "                fname = os.fsdecode(os.path.basename(os.fspath(value))).lower()\n"
    "                is_dir_value = os.path.isdir(rv)\n"
    "                if not is_dir_value and not any(\n"
    "                    fname.endswith(ext) and len(fname) > len(ext) for ext in self.extensions\n"
    "                ):\n"
    "                    self.fail(\n"
    "                        _(\"{name} {filename!r} must have one of the extensions: {exts}.\").format(\n"
    "                            name=self.name.title(),\n"
    "                            filename=format_filename(value),\n"
    "                            exts=\", \".join(self.extensions),\n"
    "                        ),\n"
    "                        param,\n"
    "                        ctx,\n"
    "                    )\n"
    "            if self.resolve_path:\n"
    "                rv = os.path.realpath(rv)\n"
)

TESTS = '''import os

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
'''

INSTRUCTION = """# Restrict `click.Path` to allowed file extensions

Many commands only make sense for certain file types (`import data.csv`).
Add an `extensions` option to `click.Path`.

## Requirements

1. `click.Path(...)` accepts a new keyword argument `extensions`: `None`
   (default, no check), a single string, or a sequence of strings.
2. Extensions are normalised and stored in the attribute `extensions` as a
   tuple of lower-case strings with a leading dot, in the given order
   (`["CSV", ".Json"]` -> `(".csv", ".json")`). `None` stays `None`.
   An empty string raises `ValueError` at construction.
3. During conversion, if `extensions` is set, the **file name** part of the
   value must end with one of the extensions (case-insensitive) **and** have
   at least one character before it (`.csv` alone is rejected; `a.b.csv` is
   accepted; `data.csv.bak` is rejected).
4. Violations fail with:
   `<Name> '<value>' must have one of the extensions: <ext1>, <ext2>.`
   where `<Name>` is the type's display name title-cased as in other `Path`
   errors (e.g. `Path`, `File`) and the extensions are listed as stored.
5. The extension check happens **before** the existence check, so a missing
   file with a wrong extension reports the extension error.
6. Values that are existing directories are not checked. A single dash
   accepted through `allow_dash=True` is not checked.
7. Existing `Path` behaviour and its `to_info_dict()` output must not change.
"""


def build(v):
    return TaskSpec(
        task_id="click-path-allowed-extensions",
        family="path_ext",
        title="Allowed file extensions for click.Path",
        category="validation-rule",
        difficulty="easy",
        instruction=INSTRUCTION,
        edits=[
            Edit("src/click/types.py", SIG_OLD, SIG_NEW, mode="replace"),
            Edit("src/click/types.py", CHECK_OLD, CHECK_NEW, mode="replace"),
        ],
        test_module="test_forge_path_ext.py",
        test_code=TESTS,
        novelty_terms=["must have one of the extensions", "self.extensions"],
        mutants=[
            Mutant("src/click/types.py", "fname.endswith(ext) and len(fname) > len(ext)", "fname.endswith(ext)", "bare '.csv' accepted"),
            Mutant("src/click/types.py", "fname = os.fsdecode(os.path.basename(os.fspath(value))).lower()",
                   "fname = os.fsdecode(os.path.basename(os.fspath(value)))", "case-sensitive match"),
            Mutant("src/click/types.py", "is_dir_value = os.path.isdir(rv)", "is_dir_value = False", "directories rejected"),
            Mutant("src/click/types.py", "                ext = ext.lower()\n", "", "extensions not lower-cased"),
        ],
        touched_api=["click.Path(extensions=...)"],
    )


BLUEPRINT = Blueprint("path_ext", "validation-rule", [{}], build)
