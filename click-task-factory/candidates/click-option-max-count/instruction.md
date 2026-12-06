# Option count max_count limit

## Summary
Add an optional maximum to count options so a command can reject invocations that repeat an option too many times. This lets command authors bound verbosity levels or other occurrence-count settings while preserving the existing behavior of count options that do not set a maximum.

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
    count=False,
    max_count: int | None = None,
    allow_from_autoenv=True,
    type=None,
    help=None,
    hidden=False,
    show_choices=True,
    show_envvar=False,
    deprecated=False,
    **attrs,
)

option(*param_decls, cls=None, **attrs)
```

`max_count` is the largest permitted count-option value. It defaults to `None`, which means no maximum. Pass it directly to `Option` or as a keyword to `click.option`, such as `@click.option("-v", "--verbose", count=True, max_count=3)`.

## Behaviour
1. `max_count=None` disables the limit and leaves existing count-option behavior unchanged.
2. A non-`None` `max_count` is valid only when `count=True`.
3. A valid `max_count` is a positive integer. Boolean values are not accepted, even though `bool` is a subclass of `int`.
4. A count option’s value is its occurrence count. The limit is inclusive: a value equal to `max_count` is accepted; a value greater than `max_count` raises `BadParameter`.
5. The limit is checked against the value Click resolves for the option, after normal value-source precedence and conversion. Thus, a count supplied by the command line, an environment variable, or an explicit default is subject to the limit.
6. When no value is supplied and no explicit default overrides the count option’s usual default, its value is `0`. Since `max_count` must be positive, this value does not exceed the limit.
7. Each invocation has its own count. Repeating an option across separate invocations does not accumulate counts.
8. A maximum does not appear in help output and does not change the option’s help text. Standard help handling takes precedence over count-limit validation; requesting help displays help as usual.
9. With `multiple=True`, existing Click validation and behavior for count options remain unchanged.

## Errors
- When `max_count` is not `None` and `count=False`, construction raises `TypeError` with the exact message `max_count is only valid when count=True`.
- When `max_count` is not a positive integer, including when it is a boolean, construction raises `TypeError` with the exact message `max_count must be a positive integer`. This validation takes precedence over the `count=True` requirement if both conditions are violated.
- When the resolved count exceeds `max_count`, processing raises `click.BadParameter`. For a count of 4 and a maximum of 3, the exception message is `count 4 exceeds maximum 3`. With `-v` and `--verbose` as the option names and no environment-variable hint, the user sees `Error: Invalid value for '-v' / '--verbose': count 4 exceeds maximum 3`. Other counts and limits use the same wording with their respective decimal values. If `show_envvar=True` and an environment variable is set, Click includes its usual environment-variable hint in the parameter name.

## Examples
```python
import click
from click.testing import CliRunner

@click.command()
@click.option("-v", "--verbose", count=True, max_count=3)
def cli(verbose):
    click.echo(verbose)

result = CliRunner().invoke(cli, ["-vvv"])
assert result.exit_code == 0
assert result.output == "3\n"
```

```python
import click
from click.testing import CliRunner

@click.command()
@click.option("-v", "--verbose", count=True, max_count=3)
def cli(verbose):
    click.echo(verbose)

result = CliRunner().invoke(cli, ["-vvvv"])
assert result.exit_code == 2
assert result.output == (
    "Usage: cli [OPTIONS]\n"
    "Try 'cli --help' for help.\n"
    "\n"
    "Error: Invalid value for '-v' / '--verbose': count 4 exceeds maximum 3\n"
)
```

## Constraints
- Code that does not set `max_count` must retain its existing behavior, including count defaults, parsing, help output, and error messages.
- Do not change existing help output when `max_count` is used.
- Use no new dependencies; only the Python standard library and existing Click functionality may be used.
