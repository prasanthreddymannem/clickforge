# Support mutually exclusive options with `exclusive_with`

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
