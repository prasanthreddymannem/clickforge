# Add an "Examples" section to command help pages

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
