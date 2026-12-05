# Add a `click.Duration` parameter type

Command-line tools often take time spans (`--timeout 1h30m`, `--retry-after 250ms`).
Add a new parameter type **`click.Duration`** that converts such strings into
`datetime.timedelta` objects.

## Requirements

1. `click.Duration` must be importable from the top-level `click` package and be
   usable as `type=click.Duration(...)` on options and arguments. Its `name`
   attribute is `"duration"`, so the default metavar shown in help is `DURATION`.
2. Accepted input (case-insensitive; spaces anywhere are ignored):
   * a bare non-negative number such as `90` or `1.5`, meaning seconds;
   * one or more `<number><unit>` components, where the number may have a
     decimal part and the unit is one of `d`, `h`, `m`, `s`, `ms`
     (e.g. `45s`, `1h30m`, `1.5h`, `1d2h3m4s`, `250ms`, `1m30s500ms`).
   * Each unit may appear **at most once**, and units must be written from the
     **largest to the smallest** (`30m1h` and `1h1h` are invalid).
3. Anything else is rejected: an empty string, an unknown unit (`10x`), a unit
   without a number (`h`), a negative value (`-5s`), a malformed number
   (`1.5.2s`) or a trailing number without a unit (`1h 30`, which is `1h30`
   once spaces are removed). The usage error message must be
   `'<value>' is not a valid duration.` where `<value>` is the original input
   shown with `repr()`, like other click types do.
4. If the value is already a `datetime.timedelta`, it is returned unchanged
   (still subject to bounds).
5. Optional keyword arguments `min` and `max` (each a `datetime.timedelta` or
   `None`, both inclusive). Passing any other type raises `TypeError` when the
   type is constructed. Out-of-range values fail with:
   * `<value> is shorter than the minimum of <min>.`
   * `<value> is longer than the maximum of <max>.`
   where values are formatted with `str()` of the `timedelta` (e.g. `0:00:09`).
6. Do not change the behaviour of any existing parameter type.
