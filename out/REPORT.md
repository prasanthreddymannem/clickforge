# clickforge validation report

* Repository: pallets/click @ `8.5.1` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`)
* Candidates: 6, accepted: **6**, rejected: 0

| Task | Category | Difficulty | F2P | P2P | nop | oracle | flaky | mutants killed | novelty | leak |
|---|---|---|---|---|---|---|---|---|---|---|
| `click-duration-param-type` | new-param-type | medium | 24 | 2434 | ✅ 0.0 | ✅ 1.0 | ✅ | 12/12 | ✅ | ✅ |
| `click-bytesize-param-type` | new-param-type | medium | 30 | 2434 | ✅ 0.0 | ✅ 1.0 | ✅ | 12/12 | ✅ | ✅ |
| `click-option-exclusive-with` | param-interaction | hard | 10 | 2434 | ✅ 0.0 | ✅ 1.0 | ✅ | 5/5 | ✅ | ✅ |
| `click-group-command-aliases` | command-dispatch | hard | 10 | 2434 | ✅ 0.0 | ✅ 1.0 | ✅ | 7/7 | ✅ | ✅ |
| `click-path-allowed-extensions` | validation-rule | easy | 17 | 2434 | ✅ 0.0 | ✅ 1.0 | ✅ | 11/11 | ✅ | ✅ |
| `click-help-examples-section` | help-formatting | medium | 7 | 2434 | ✅ 0.0 | ✅ 1.0 | ✅ | 8/8 | ✅ | ✅ |

## Mutation testing details

### `click-duration-param-type`
* ✅ killed - allows repeated units
* ✅ killed - wrong millisecond factor
* ✅ killed - min bound not inclusive
* ✅ killed - case-sensitive units
* ✅ killed - auto: > -> >= in `if self.max is not None and td > self.max:`
* ✅ killed - auto: and -> or in `if self.max is not None and td > self.max:`
* ✅ killed - auto: drop .lower() in `text = str(value).strip().lower().replace(" ", "")`
* ✅ killed - auto: < -> <= in `if self.min is not None and td < self.min:`
* ✅ killed - auto: <= -> < in `if order <= last:`
* ✅ killed - auto: == -> != in `if pos == len(text):`
* ✅ killed - auto: != -> == in `if m.start() != pos:`
* ✅ killed - auto: and -> or in `if bound is not None and not isinstance(bound, _dt.timedelta`

### `click-bytesize-param-type`
* ✅ killed - MiB treated as decimal
* ✅ killed - binary flag ignored
* ✅ killed - fractional bytes silently truncated
* ✅ killed - max not inclusive
* ✅ killed - auto: > -> >= in `if self.max is not None and size > self.max:`
* ✅ killed - auto: and -> or in `if self.max is not None and size > self.max:`
* ✅ killed - auto: drop .lower() in `unit = m.group(2).lower() if m else None`
* ✅ killed - auto: and -> or in `elif self.binary and unit not in ("", "b"):`
* ✅ killed - auto: and -> or in `if m is None or (unit not in self._DECIMAL and unit not in s`
* ✅ killed - auto: or -> and in `if m is None or (unit not in self._DECIMAL and unit not in s`
* ✅ killed - auto: == -> != in `if unit == "k":`
* ✅ killed - auto: and -> or in `if isinstance(value, int) and not isinstance(value, bool):`

### `click-option-exclusive-with`
* ✅ killed - defaults counted as explicit
* ✅ killed - wrong order in message
* ✅ killed - check never runs
* ✅ killed - unknown names silently ignored
* ✅ killed - auto: and -> or in `and ctx.get_parameter_source(other_name) in explicit`

### `click-group-command-aliases`
* ✅ killed - aliases not resolved
* ✅ killed - help formatting wrong
* ✅ killed - alias/command collision not detected
* ✅ killed - alias order not preserved
* ✅ killed - auto: or -> and in `self.aliases: tuple[str, ...] = tuple(aliases or ())`
* ✅ killed - auto: return None in `return candidate`
* ✅ killed - auto: == -> != in `if alias == name:`

### `click-path-allowed-extensions`
* ✅ killed - bare '.csv' accepted
* ✅ killed - case-sensitive match
* ✅ killed - directories rejected
* ✅ killed - extensions not lower-cased
* ✅ killed - auto: drop 'not' in `if not is_dir_value and not any(`
* ✅ killed - auto: drop .lower() in `fname = os.fsdecode(os.path.basename(os.fspath(value))).lowe`
* ✅ killed - auto: drop .lower() in `ext = ext.lower()`
* ✅ killed - auto: drop 'not' in `if not ext:`
* ✅ killed - auto: > -> >= in `fname.endswith(ext) and len(fname) > len(ext) for ext in sel`
* ✅ killed - auto: and -> or in `if not is_dir_value and not any(`
* ✅ killed - auto: and -> or in `fname.endswith(ext) and len(fname) > len(ext) for ext in sel`

### `click-help-examples-section`
* ✅ killed - description printed after the command
* ✅ killed - subcommand path lost
* ✅ killed - no blank line between examples
* ✅ killed - section in wrong place
* ✅ killed - auto: and -> or in `elif isinstance(example, tuple) and len(example) == 2:`
* ✅ killed - auto: or -> and in `for example in examples or ():`
* ✅ killed - auto: == -> != in `elif isinstance(example, tuple) and len(example) == 2:`
* ✅ killed - auto: drop 'not' in `if not self.examples:`

