# Argument Default in Help Output

## Summary
Add an opt-in `show_default` flag to `click.Argument` so users can see an argument’s default in command help. When enabled, a non-`None` effective default is appended to the argument’s help text, making defaults easier to discover without changing existing help output by default.

## API
```python
from click import Argument

Argument(param_decls, required=None, help=None, show_default=False, **attrs)
```

`show_default` is a boolean flag. When `True`, the argument’s help record displays its effective default when that value is not `None`. All other parameters retain their existing meanings.

## Behaviour
1. With `show_default=False`, an argument’s help record is unchanged.
2. With `show_default=True`, obtain the effective default using the same value as `get_default(ctx)`. This includes a value supplied through the context’s default map and evaluates callable defaults through `get_default(ctx)`.
3. If the effective default is not `None`, append ` [default: VALUE]` to non-empty argument help text, where `VALUE` is `str(effective_default)`. If the help text is empty or `None`, the help record’s description is `[default: VALUE]` with no leading space.
4. If the effective default is `None`, or no default is configured, do not append a default annotation.
5. Values such as `0`, `False`, and the empty string are non-`None` defaults and are displayed using `str(value)`.
6. An environment-variable value and a value supplied on the command line do not count as the default for help display. Help displays the effective configured default, not a value supplied for a particular invocation.
7. A callable default is evaluated when a help record is generated with `show_default=True`. It is not evaluated for this feature when `show_default=False`; a later help request evaluates it again.
8. Displaying a default does not change whether the argument is required, its metavar, or its parsing and value conversion.
9. An argument’s positional-arguments help section continues to appear only when at least one argument has `help is not None`. Showing a default does not cause that section to appear. If the section appears, each argument’s record follows the rules above.

## Errors
- No new errors.

## Examples
```python
import click
from click.testing import CliRunner


@click.command()
@click.argument(
    "name",
    default="world",
    show_default=True,
    help="Name to greet.",
)
def greet(name):
    click.echo(f"Hello, {name}!")


result = CliRunner().invoke(greet, ["--help"])
assert result.exit_code == 0
assert "[NAME]  Name to greet. [default: world]" in result.output
```

```python
import click
from click.testing import CliRunner


@click.command()
@click.argument("name", default=lambda: "guest", show_default=True, help="")
def greet(name):
    click.echo(f"Hello, {name}!")


result = CliRunner().invoke(greet, ["--help"])
assert result.exit_code == 0
assert "[NAME]  [default: guest]" in result.output
```

## Constraints
- Code that does not pass `show_default=True` must retain its existing argument help output and error behavior.
- Existing argument requiredness, parsing, and conversion behavior must remain unchanged.
- Keep existing help-section visibility rules: showing a default alone must not add a positional-arguments section.
- Use no new dependencies.
