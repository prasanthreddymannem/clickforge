# Add a `click.ByteSize` parameter type

Tools that deal with files, caches and uploads need sizes like `--max-upload 10MB`
or `--cache 1.5GiB`. Add a new parameter type **`click.ByteSize`** that converts
such values to an `int` number of bytes.

## Requirements

1. `click.ByteSize` is importable from the top-level `click` package. Its
   `name` is `"bytesize"`, so the default metavar in help is `BYTESIZE`.
2. Input is a non-negative number (optionally with a decimal part), optionally
   followed by spaces and a unit. Units are case-insensitive:
   * no unit or `B`: bytes;
   * decimal units `k`/`kB` (10^3), `MB` (10^6), `GB` (10^9), `TB` (10^12);
   * binary units `KiB` (2^10), `MiB` (2^20), `GiB` (2^30), `TiB` (2^40).
3. Constructor argument `binary=False`. When `binary=True`, the **decimal**
   spellings `kB`/`k`, `MB`, `GB`, `TB` are interpreted as powers of 1024
   instead (so `10MB` is 10485760). Binary spellings and plain bytes are
   unaffected by this flag.
4. Invalid input (empty, unit without number, unknown unit, negative or
   malformed number, units split by spaces such as `5 M B`) fails with
   `'<value>' is not a valid byte size.`
5. If the computed size is not a whole number of bytes (e.g. `1.5B`), fail with
   `'<value>' is not a whole number of bytes.`
6. Optional `max` (int, inclusive). Larger sizes fail with
   `<size> bytes exceeds the maximum of <max> bytes.`
7. An `int` value passed programmatically is returned unchanged (subject to `max`).
