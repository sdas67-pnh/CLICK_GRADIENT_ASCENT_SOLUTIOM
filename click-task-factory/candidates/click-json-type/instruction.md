# click.JSON parameter type

## Summary
Add a public `click.JSON` parameter type that decodes textual parameter values with Python’s standard JSON decoder. It lets command-line interfaces accept JSON objects, arrays, strings, numbers, booleans, and null as typed values. Existing parameter types and conversions remain unchanged unless `click.JSON()` is used.

## API
```python
from click import JSON
from click.types import JSON

class JSON(ParamType):
    def __init__(self) -> None: ...
```

`click.JSON` and `click.types.JSON` refer to the same class. Construct it with no arguments and use the instance as a parameter’s `type`, for example `type=click.JSON()`. Its public type name and default metavar are both `JSON`.

## Behaviour
1. For a string value, `JSON()` calls Python’s standard `json.loads` and returns the decoded Python value.
2. Decoding applies to string values regardless of whether they came from the command line, an environment variable, a prompt, or a string default.
3. Non-string values, including already-decoded Python defaults, are returned unchanged.
4. JSON objects decode to dictionaries, arrays to lists, strings to strings, numbers to integers or floats as determined by `json.loads`, booleans to `True` or `False`, and `null` to `None`.
5. An empty string, whitespace-only string, or any other string rejected by `json.loads` is invalid.
6. Decoder behavior matches Python’s standard `json.loads` defaults. In particular, values such as `NaN` and `Infinity` accepted by that decoder are accepted; duplicate object keys use the decoder’s default behavior.
7. The type does not alter parameter defaults, environment-variable lookup, parameter precedence, or other parameter types.
8. For options, the default metavar shown in help is `JSON`. Using `JSON()` does not otherwise change help output.

## Errors
- When a string value is rejected by `json.loads`, conversion raises `click.BadParameter`. The exception message is `Invalid JSON value: ` followed by the Python `repr` of the original input. For example, an empty string produces the user-visible line `Error: Invalid value for '--value': Invalid JSON value: ''` for an option named `--value`; the usage and help-suggestion lines, if any, follow Click’s existing behavior.

## Examples
```python
import click
from click.testing import CliRunner

@click.command()
@click.option("--value", type=click.JSON())
def cli(value):
    click.echo(value["answer"])

result = CliRunner().invoke(cli, ["--value", '{"answer": 42}'])
assert result.exit_code == 0
assert result.output == "42\n"
```

```python
import click
from click.testing import CliRunner

@click.command()
@click.option("--value", type=click.JSON())
def cli(value):
    click.echo(value is None)

result = CliRunner().invoke(cli, ["--value", "null"])
assert result.exit_code == 0
assert result.output == "True\n"
```

```python
import click
from click.testing import CliRunner

@click.command()
@click.option("--value", type=click.JSON())
def cli(value):
    click.echo(value)

result = CliRunner().invoke(cli, ["--value="])
assert result.exit_code == 2
assert result.output == (
    "Usage: cli [OPTIONS]\n"
    "Try 'cli --help' for help.\n"
    "\n"
    "Error: Invalid value for '--value': Invalid JSON value: ''\n"
)
```

## Constraints
- Code that does not use `click.JSON()` must retain its existing behavior, help output, and error messages.
- Do not change the behavior of existing parameter types or other conversion paths.
- Use only the Python standard library; no new dependencies.
