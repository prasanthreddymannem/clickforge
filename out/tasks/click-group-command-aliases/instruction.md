# Add command aliases to click groups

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
