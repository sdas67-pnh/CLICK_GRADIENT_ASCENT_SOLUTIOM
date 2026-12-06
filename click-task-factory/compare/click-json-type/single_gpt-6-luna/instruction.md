# click.JSON parameter type

## Summary
Add a `JSON` parameter type that parses a value using Python’s standard-library JSON decoder and returns the corresponding Python value. This lets command-line options and arguments accept JSON objects, arrays, strings, numbers, booleans, and null without requiring callers to parse them in their callbacks.

## API
```python
from click import JSON
from click.types import JSON

JSON()
```

`JSON` is a public `ParamType` class. Its constructor takes no arguments. Use an instance as a parameter’s `type`, for example `type=click.JSON()`.

## Behaviour
1. `JSON()` converts string values with the behavior of `json.loads` and returns the resulting Python value. Objects become dictionaries, arrays become lists, strings become Python strings, numbers become Python numbers, booleans become `True` or `False`, and JSON null becomes `None`.
2. A JSON string must represent exactly one value. Leading and trailing JSON whitespace is accepted. Empty strings, whitespace-only strings, malformed JSON, and strings with trailing non-whitespace content are invalid.
3. The standard-library decoder’s default behavior applies. In particular, duplicate object keys use the last value, and the decoder’s accepted `NaN`, `Infinity`, and `-Infinity` tokens are accepted.
4. A string obtained from the command line, an environment variable, a prompt, or a string default is parsed the same way. An empty environment-variable value is invalid JSON.
5. A value of `None` passed to the type is returned unchanged. This allows an unset optional parameter or a Python `None` default to remain `None`; it is distinct from the string `"null"`, which is parsed and also returns `None`.
6. Any other non-string value is invalid and raises `click.BadParameter`. Its detail message includes the value’s Python `repr`, using the format `Invalid JSON value: {value!r}`.
7. JSON decoding failures raise `click.BadParameter` with the same detail-message format, using the original input’s Python `repr`.
8. The type is named `json`. When Click displays a type metavar for a parameter using this type, it is `JSON`.
9. The type works with existing arguments, options, callbacks, prompts, environment variables, defaults, and context settings according to their normal Click behavior. It does not change help output or conversion behavior for parameters that do not use `JSON()`.

## Errors
- When a non-empty string is malformed JSON, or contains trailing non-whitespace content, conversion raises `click.BadParameter`. For the input `nope`, the detail message is `Invalid JSON value: 'nope'`. For an option named `--data`, the user sees `Error: Invalid value for '--data': Invalid JSON value: 'nope'`.
- When an empty or whitespace-only string is converted, conversion raises `click.BadParameter`. For the empty string, the detail message is `Invalid JSON value: ''`. For an option named `--data`, the user sees `Error: Invalid value for '--data': Invalid JSON value: ''`.
- When a value other than a string or `None` is converted, conversion raises `click.BadParameter`. Its detail message is `Invalid JSON value: ` followed by the value’s Python `repr`. For example, for the integer value `3`, the detail message is `Invalid JSON value: 3`.

## Examples
```python
import click
from click.testing import CliRunner


@click.command()
@click.option("--data", type=click.JSON(), required=True)
def cli(data):
    click.echo(repr(data))


runner = CliRunner()

result = runner.invoke(cli, ["--data", '{"items": [1, true, null]}'])
assert result.exit_code == 0
assert result.output == "{'items': [1, True, None]}\n"

result = runner.invoke(cli, ["--data", "nope"])
assert result.exit_code == 2
assert result.output == (
    "Usage: cli [OPTIONS]\n"
    "Try 'cli --help' for help.\n"
    "\n"
    "Error: Invalid value for '--data': Invalid JSON value: 'nope'\n"
)
```

```python
import click
from click.testing import CliRunner


@click.command()
@click.argument("value", type=click.JSON())
def cli(value):
    click.echo(repr(value))


result = CliRunner().invoke(cli, ["null"])
assert result.exit_code == 0
assert result.output == "None\n"
```

## Constraints
- Code that does not use `click.JSON()` must retain its existing behavior, help output, and error messages.
- Use only the Python standard library; no new dependencies are required.
