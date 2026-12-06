# Argument Defaults in Help Output

## Summary
Add an opt-in `show_default` setting for arguments so their defaults can be seen in command help. This helps users understand what value an argument will use when they omit it. Existing argument help output remains unchanged unless `show_default=True` is set.

## API
```python
from click import Argument, argument

Argument(param_decls, required=None, help=None, show_default=False, **attrs)
argument(*param_decls, cls=None, **attrs)
```

`show_default` is a boolean flag on `Argument`; it is also accepted as a keyword through the existing `argument` decorator. When true, a non-`None` effective default is included in the argument’s help record.

## Behaviour
1. When `show_default` is false, the argument’s help record is unchanged.
2. When `show_default` is true, obtain the effective default using `get_default(ctx)`. This includes a default supplied by the context’s default map. An environment variable or a value supplied by the user at invocation time does not count as a default for this feature.
3. If the effective default is `None`, leave the help record unchanged.
4. If the effective default is not `None`, convert it to text with `str(value)` and append ` [default: value]` to non-empty argument help text.
5. If the effective default is not `None` and the argument has no help text, return a help record whose first item is the argument metavar and whose second item is `[default: value]`. `None` and the empty string count as no help text; whitespace-only help text counts as help text.
6. A callable default is evaluated through `get_default(ctx)` when the help record is generated. It is evaluated again if the help record is generated again; its result is not cached by this feature.
7. The argument metavar and all existing help-record content remain unchanged apart from the specified default suffix. The suffix uses one ASCII space before `[default: value]`.

## Errors
- No new errors.

## Examples
```python
import click
from click.testing import CliRunner

@click.command("cli")
@click.argument("count", default=4, show_default=True, help="Number of items.")
def cli(count):
    pass

result = CliRunner().invoke(cli, ["--help"])

assert result.exit_code == 0
assert "COUNT  Number of items. [default: 4]\n" in result.output
```

```python
import click
from click.testing import CliRunner

@click.command("cli")
@click.argument("count", default=4, show_default=True)
def cli(count):
    pass

result = CliRunner().invoke(cli, ["--help"])

assert result.exit_code == 0
assert "COUNT  [default: 4]\n" in result.output
```

## Constraints
- Code that does not set `show_default=True` must retain its existing argument help output and behaviour.
- Help output for options, commands, and other parameters must not change.
- Do not add dependencies; use only the Python standard library.
