# Option count max_count limit

## Summary
Add an optional upper bound to count options so a command can reject more occurrences than it permits. This lets users configure limits such as a maximum verbosity level while preserving existing count-option behavior when no limit is set.

## API
```python
from click import Option, option

Option.__init__(
    self,
    param_decls=None,
    type=None,
    required=False,
    default=UNSET,
    callback=None,
    nargs=None,
    multiple=False,
    metavar=None,
    expose_value=True,
    is_eager=False,
    envvar=None,
    shell_complete=None,
    deprecated=False,
    help=None,
    max_count: int | None = None,
)

option(*param_decls, cls=None, **attrs)
```

`max_count` is the largest permitted value for a count option. It defaults to `None`, which means no maximum. Pass it to the decorator as a keyword argument, for example `@option("-v", "--verbose", count=True, max_count=3)`.

## Behaviour
1. When `max_count` is `None`, the option behaves exactly as it does today, whether or not `count=True`.
2. A non-`None` `max_count` is valid only when `count=True`.
3. A non-`None` `max_count` must be a positive integer. Booleans are not accepted as integers for this parameter.
4. For a count option with a maximum, Click checks the final resolved option value after its normal value resolution and conversion. This applies whether the value came from command-line occurrences, an environment variable, or an explicit default.
5. If the final count value is equal to or less than `max_count`, the option is accepted unchanged.
6. If the final count value is greater than `max_count`, Click raises `BadParameter` for that option. The message includes the resolved count and the maximum, in the form `count N exceeds maximum M`.
7. An omitted count option with Click’s implicit default value of `0` is accepted and has value `0`.
8. The maximum does not change the option’s help text or usage output.

## Errors
- When a non-`None` `max_count` is used with `count=False`, construction of the option raises `TypeError` with the exact message `max_count requires count=True.`
- When a non-`None` `max_count` is not a positive integer, including when it is a boolean, construction of the option raises `TypeError` with the exact message `max_count must be a positive integer.`
- When the resolved count exceeds the maximum, Click raises `BadParameter`. For a count of `4` and a maximum of `3`, its message is `count 4 exceeds maximum 3`; with option declarations `-v` and `--verbose`, the user sees the `Error:` line `Error: Invalid value for '-v' / '--verbose': count 4 exceeds maximum 3`.

## Examples
```python
import click
from click.testing import CliRunner


@click.command(name="cli")
@click.option("-v", "--verbose", count=True, max_count=3)
def cli(verbose):
    click.echo(verbose)


result = CliRunner().invoke(cli, ["-v", "-v"])
assert result.exit_code == 0
assert result.output == "2\n"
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
- Count options without `max_count`, and all code that does not use this feature, must retain their existing parsing, defaults, help output, and error messages.
- Adding a maximum must not change an option’s help text or usage output.
- The change must not add dependencies; only the Python standard library may be used.
