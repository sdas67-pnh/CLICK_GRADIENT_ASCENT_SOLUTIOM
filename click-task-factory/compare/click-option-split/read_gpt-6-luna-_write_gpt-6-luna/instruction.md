# Delimiter Splitting for Multiple Options

## Summary
Add an optional delimiter to multiple options so one supplied value can produce several values. Each piece is converted using the option’s declared type and combined with pieces from other occurrences in order. This is useful when users want to provide several values in one option occurrence, such as `--tag a,b`.

## API
```python
from click import Option, option

Option.__init__(
    self,
    param_decls=None,
    show_default=None,
    prompt=False,
    confirmation_prompt=False,
    prompt_required=True,
    hide_input=False,
    is_flag=None,
    flag_value=UNSET,
    multiple=False,
    split=None,
    count=False,
    allow_from_autoenv=True,
    type=None,
    help=None,
    hidden=False,
    show_choices=True,
    show_envvar=False,
    deprecated=False,
    **attrs,
) -> None

option(*param_decls, cls=None, **attrs)
```

`split` is a string delimiter, or `None` to disable splitting. It is accepted by `Option` and forwarded by `@option(...)` to the option class.

## Behaviour
1. With `split=None`, option parsing and conversion behave exactly as they do without this feature.
2. A non-`None` `split` is valid only when `multiple=True`.
3. The delimiter is a literal string. It may contain multiple characters and is not interpreted as a regular expression.
4. For each supplied string value, split at every occurrence of the delimiter before converting any pieces. Convert each piece independently with the option’s declared type.
5. Concatenate converted pieces in order: first by option occurrence, then by piece within that occurrence. The final value retains Click’s existing multiple-option return shape.
6. Preserve empty pieces and whitespace; do not trim pieces. A value with no delimiter produces one unchanged piece. An empty string value produces one empty piece.
7. Apply splitting to string values supplied on the command line, through an environment variable, or through a prompt. For an environment variable, Click’s existing environment-variable decomposition happens first; split each resulting string value afterward.
8. Do not split defaults. Defaults retain Click’s existing multiple-option handling.
9. Callbacks receive the final converted multiple-option value, as they do for other multiple options.
10. Help output and option display are unchanged by `split`.

## Errors
- When `split` is an empty string at option construction, raise `ValueError` with the exact message `split delimiter must not be empty`.
- When `split` is neither `None` nor a string, raise `TypeError` with the exact message `split must be a string or None`.
- When `split` is a non-empty string and `multiple=False` at option construction, raise `TypeError` with the exact message `split requires multiple=True`.
- When an option with `type=click.INT` receives a split piece that is not a valid integer, such as `x` for an option named `--tag`, raise `click.BadParameter` with the exact message `Invalid value for '--tag': 'x' is not a valid integer.` The user sees `Error: Invalid value for '--tag': 'x' is not a valid integer.`

## Examples
```python
import click
from click.testing import CliRunner

@click.command()
@click.option("--tag", multiple=True, split=",")
def cli(tag):
    click.echo(repr(tag))

result = CliRunner().invoke(cli, ["--tag", "a,b", "--tag", "c"])

assert result.exit_code == 0
assert result.output == "('a', 'b', 'c')\n"
```

```python
import click
from click.testing import CliRunner

@click.command()
@click.option("--tag", multiple=True, split=",")
def cli(tag):
    click.echo(repr(tag))

result = CliRunner().invoke(cli, ["--tag", "a,,b"])

assert result.exit_code == 0
assert result.output == "('a', '', 'b')\n"
```

```python
import click
from click.testing import CliRunner

@click.command()
@click.option("--tag", multiple=True, split=",", type=click.INT)
def cli(tag):
    click.echo(repr(tag))

result = CliRunner().invoke(cli, ["--tag", "1,x"])

assert result.exit_code == 2
assert result.output == (
    "Usage: cli [OPTIONS]\n"
    "Try 'cli --help' for help.\n"
    "\n"
    "Error: Invalid value for '--tag': 'x' is not a valid integer.\n"
)
```

## Constraints
- Code that does not use `split` must retain its existing option parsing, conversion, defaults, environment-variable handling, callbacks, help output, and error messages.
- Do not change existing help text or option display when `split` is used.
- Do not add dependencies; use only the standard library.
