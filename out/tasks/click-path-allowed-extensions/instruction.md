# Restrict `click.Path` to allowed file extensions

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
