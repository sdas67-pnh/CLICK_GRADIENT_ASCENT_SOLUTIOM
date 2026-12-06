# click.JSON parameter type

## Summary
Add a public `click.JSON` parameter type that parses string parameter values as JSON and returns the corresponding Python value. This lets command-line options and arguments accept JSON objects, arrays, strings, numbers, booleans, and null. The new type is opt-in; existing parameter types and conversion behavior remain unchanged.

## API
```python
from click import JSON
from click.types import JSON

JSON()
```

`JSON` is a `ParamType` class with a no-argument constructor. It is also available as `click.JSON()`. String values are parsed as JSON; already-typed non-string values are passed through unchanged.

## Behaviour
1. A string value is parsed using the standard library’s default `json.loads` behavior. The returned value is the resulting Python object, including `dict`, `list`, `str`, `int`, `float`, `bool`, or `None`.
2. JSON `null` converts to Python `None`. JSON strings must include their JSON quotation marks; for example, the input `"hello"` converts to the Python string `hello`.
3. Valid JSON may have leading or trailing whitespace. Empty strings and strings containing only whitespace are invalid.
4. Parsing follows the standard library’s default `json.loads` behavior, including its handling of duplicate object keys and non-standard numeric constants such as `NaN` and `Infinity`.
5. A string value is parsed regardless of whether it came from the command line, an environment variable, or a string default. An empty or malformed string from any of these sources is invalid.
6. Non-string values, including non-string defaults, are returned unchanged and are not JSON-encoded or validated.
7. Missing values and default handling otherwise follow the existing parameter behavior. In particular, a missing value is not treated as JSON `null`.
8. The type does not add or alter help text, option declarations, context settings, or parameter-source behavior.

## Errors
- When a string value is empty or is not accepted by `json.loads`, raise `click.BadParameter`. The exception message is `Invalid JSON value: ` followed by the Python `repr` of the input string. For an empty string, the exact exception message is `Invalid JSON value: ''`. For the input `{`, it is `Invalid JSON value: '{'`.
- When the invalid value is supplied to an option named `--payload`, the empty-string error appears on the `Error:` line as `Error: Invalid value for '--payload': Invalid JSON value: ''`. For the input `{`, it appears as `Error: Invalid value for '--payload': Invalid JSON value: '{'`. Click displays the usual usage and help hint before that line.

## Examples
```python
import click
from click.testing import CliRunner


@click.command()
@click.option("--payload", type=click.JSON())
def cli(payload):
    click.echo(payload["count"])


result = CliRunner().invoke(cli, ["--payload", '{"count": 3}'])

assert result.exit_code == 0
assert result.output == "3\n"
```

```python
import click
from click.testing import CliRunner


@click.command()
@click.option("--payload", type=click.JSON())
def cli(payload):
    click.echo(payload)


result = CliRunner().invoke(cli, ["--payload", "{"])

assert result.exit_code == 2
assert result.output == (
    "Usage: cli [OPTIONS]\n"
    "Try 'cli --help' for help.\n"
    "\n"
    "Error: Invalid value for '--payload': Invalid JSON value: '{'\n"
)
```

## Constraints
- Code that does not use `click.JSON()` must retain its existing behavior, help output, and error messages.
- The new type must be exported from both `click` and `click.types`.
- Use only the Python standard library; do not add dependencies.
