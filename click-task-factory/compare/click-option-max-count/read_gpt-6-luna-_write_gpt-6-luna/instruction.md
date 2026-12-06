# Option Count Maximum

## Summary
Add an optional upper limit to counted options, such as verbosity flags, so users can reject excessive repetitions instead of silently accepting them. The limit is inclusive and applies to the option’s resolved count value.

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

`max_count` sets the largest allowed count when `count=True`. `None` disables the limit. The `option` decorator accepts `max_count` as a keyword argument and passes it to the option class.

## Behaviour
1. When `max_count` is `None`, the option behaves exactly as it does without this feature.
2. A non-`None` `max_count` is valid only when `count=True`. It must be a positive integer; `bool` is not accepted as an integer for this parameter.
3. For a counted option with a limit, Click compares the resolved integer value with `max_count`. A value equal to the limit is accepted. A value greater than the limit is rejected; it is not clamped.
4. The limit applies to the value resolved by Click, whether it came from command-line occurrences, an environment variable, an explicit default, or a context default map. The ordinary automatically supplied default for an unprovided counted option is `0`, which is accepted.
5. The limit is checked after normal value conversion and before the option callback runs. If the limit is exceeded, the callback and command callback are not run.
6. Repeated occurrences of a counted option contribute to its count as usual. An empty command line for an otherwise unprovided counted option resolves to `0`.
7. The limit does not add text to help output or change the option’s displayed help record.
8. The limit does not change other context settings or the handling of options that do not use `max_count`.

## Errors
- When `max_count` is non-`None` but `count` is not `True`, option construction raises `TypeError` with the exact message `max_count requires count=True`.
- When `max_count` is non-`None` and is not a positive integer, or is a `bool`, option construction raises `TypeError` with the exact message `max_count must be a positive integer`.
- When the resolved count exceeds the limit, Click raises `BadParameter` with a message stating the resolved count and the maximum. For a count of four and a maximum of three, the exception message is `count 4 exceeds maximum 3`. For an option declared as `-v` and `--verbose`, the user sees the Error line `Error: Invalid value for '-v' / '--verbose': count 4 exceeds maximum 3`. The command exits with code 2 and uses Click’s normal usage-error output format.

## Examples
```python
import click
from click.testing import CliRunner

@click.command(name="cli")
@click.option("-v", "--verbose", count=True, max_count=3)
def cli(verbose):
    click.echo(verbose)

runner = CliRunner()

result = runner.invoke(cli, ["-v", "-v", "-v"])
assert result.exit_code == 0
assert result.output == "3\n"

result = runner.invoke(cli, [])
assert result.exit_code == 0
assert result.output == "0\n"
```

```python
import click
from click.testing import CliRunner

@click.command(name="cli")
@click.option("-v", "--verbose", count=True, max_count=3)
def cli(verbose):
    click.echo(verbose)

result = CliRunner().invoke(cli, ["-v", "-v", "-v", "-v"])

assert result.exit_code == 2
assert result.output == (
    "Usage: cli [OPTIONS]\n"
    "Try 'cli --help' for help.\n"
    "\n"
    "Error: Invalid value for '-v' / '--verbose': count 4 exceeds maximum 3\n"
)
```

## Constraints
- Counted options without `max_count` must retain their existing behavior, including their default handling.
- Existing help output, parsing behavior, and error messages when the feature is not used must remain unchanged.
- Do not add dependencies; use only the Python standard library.
