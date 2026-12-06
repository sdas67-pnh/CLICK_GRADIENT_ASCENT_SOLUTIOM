# Argument Default in Help Output

## Summary
Add a `show_default` flag to arguments so their default value can be included in command help. This lets users see what value an argument will use when they omit it. The flag is opt-in, so arguments that do not enable it retain their current help output.

## API
```python
from click import Argument

Argument(
    param_decls,
    required=None,
    help=None,
    show_default=False,
    **attrs,
)
```

`show_default` is a boolean flag that enables displaying the argument’s effective default in its help record. It can also be supplied as an attribute to the existing `click.argument` decorator.

## Behaviour
1. When `show_default` is `False`, the argument’s help record and help output are unchanged.
2. When `show_default` is `True`, obtain the effective default using `get_default(ctx)`. If the result is not `None`, append ` [default: VALUE]` to the argument’s help text, where `VALUE` is the result converted with `str()`.
3. If the argument has no help text and its effective default is not `None`, its help record is `(METAVAR, '[default: VALUE]')`. An empty help string is treated as no help text.
4. If the effective default is `None`, including when no default is set or a callable default returns `None`, leave the help record unchanged.
5. Callable defaults are resolved through `get_default(ctx)` when the help record is generated. They are resolved again each time a new help record is generated.
6. A default provided by the context’s default map counts if it is returned by `get_default(ctx)`. A value supplied at invocation time, including one supplied through an environment variable, is not displayed as the default.
7. Displaying a default changes help text only. It does not change the argument’s required status, parsing, value, usage metavar, or invocation behavior. Empty strings, zero, and `False` are non-`None` defaults and are displayed using `str()`.

## Errors
- No new errors.

## Examples
```python
import click
from click.testing import CliRunner


@click.command()
@click.argument("name", default="world", show_default=True)
def cli(name):
    pass


result = CliRunner().invoke(cli, ["--help"])

assert result.exit_code == 0
assert result.output == (
    "Usage: cli [OPTIONS] NAME\n"
    "\n"
    "Arguments:\n"
    "  NAME  [default: world]\n"
    "\n"
    "Options:\n"
    "  --help  Show this message and exit.\n"
)
```

```python
import click
from click.testing import CliRunner


@click.command()
@click.argument(
    "count",
    default=lambda: 4,
    help="Number of items",
    show_default=True,
)
def cli(count):
    pass


result = CliRunner().invoke(cli, ["--help"])

assert result.exit_code == 0
assert result.output == (
    "Usage: cli [OPTIONS] COUNT\n"
    "\n"
    "Arguments:\n"
    "  COUNT  Number of items [default: 4]\n"
    "\n"
    "Options:\n"
    "  --help  Show this message and exit.\n"
)
```

## Constraints
- Arguments that do not set `show_default=True` must retain their existing help records and help output, including when they have defaults.
- Existing option help output, argument parsing, required-argument behavior, and error messages must remain unchanged.
- Do not add dependencies; use only the standard library and existing Click behavior.
