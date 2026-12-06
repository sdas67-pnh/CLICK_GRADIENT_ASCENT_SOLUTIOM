# Option disjoint_with value overlap

## Summary
Add an option relationship that prevents values supplied to one multiple option from also appearing in another multiple option. This lets command authors reject overlapping selections, such as including and excluding the same item, after Click has converted the values to their declared types.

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
    allow_from_autoenv=True,
    type=None,
    help=None,
    hidden=False,
    show_choices=True,
    show_envvar=False,
    deprecated=False,
    disjoint_with: str | None = None,
    **attrs,
)

option(*param_decls, cls=None, **attrs)
```

`disjoint_with` is an optional, case-sensitive parameter name identifying another option on the same command. It is supplied to `Option` directly or as a keyword to `click.option`. For example, `disjoint_with="exclude"` refers to an option whose Click parameter name is `exclude`, not to the option spelling `--exclude`.

## Behaviour
1. `disjoint_with=None` disables this feature for the option.
2. An option with a non-`None` `disjoint_with` must have `multiple=True`. This is checked when the `Option` is constructed, including when it is constructed through `click.option`.
3. Resolve the referenced name against options declared on the same command. The name must match exactly and is case-sensitive. Option spellings such as `--exclude` are not names; use the Click parameter name, such as `exclude`.
4. The reference must resolve to exactly one other option, and that option must have `multiple=True`. References to an option on a parent command or a different command do not qualify.
5. Validate references while the command parses parameters, even when either option has no values. A help request displays help normally and does not perform reference or overlap validation.
6. Compare values after Click has converted them to their declared types. Values are equal when their converted values compare equal; no further string conversion or case normalization is applied.
7. If either option has no values after normal Click value resolution, there is no overlap error. Nonempty values from defaults, environment variables, prompts, or command-line input all count.
8. If values overlap, raise `BadParameter` with `param` set to the option that declares `disjoint_with`. Include each distinct overlapping value once, in the order it first appears in that option’s values. Format each value using Python’s `repr`.
9. For one overlapping value, the `BadParameter` message is `value VALUE also appears in '--NAME'`, where `VALUE` is the value’s `repr` and `NAME` is the referenced parameter’s option spelling. For multiple overlapping values, use `values VALUE, VALUE also appear in '--NAME'`, with the same representation and ordering.
10. Check relationships in the command’s parameter declaration order. If multiple relationships would fail, report the first one in that order.
11. Apart from the stated validation, parsing, parameter processing, defaults, environment-variable handling, and help output retain their normal Click behaviour.

## Errors
- When constructing an option with `disjoint_with` set and `multiple=False`, raise `TypeError` with the exact message `disjoint_with requires multiple=True`.
- When parsing a command whose referenced parameter name matches no option on that command, raise `TypeError` with the exact message `Option '--include' disjoint_with='exclude' does not match an option on this command.` Here, `--include` is the spelling of the option declaring the relationship, and `exclude` is its configured reference.
- When parsing a command whose reference matches the declaring option itself, raise `TypeError` with the exact message `Option '--include' disjoint_with='include' must refer to a different option.`
- When parsing a command whose reference matches more than one option on that command, raise `TypeError` with the exact message `Option '--include' disjoint_with='exclude' matches more than one option on this command.`
- When parsing a command whose referenced option exists but has `multiple=False`, raise `TypeError` with the exact message `Option '--include' disjoint_with='exclude' must refer to an option with multiple=True.`
- When one value overlaps and the declaring option is `--include` while the referenced option is `--exclude`, raise `BadParameter` with message `value 'a' also appears in '--exclude'`. The user-visible error line is `Error: Invalid value for '--include': value 'a' also appears in '--exclude'`.
- When multiple values overlap in the order `a`, then `b`, for those same options, raise `BadParameter` with message `values 'a', 'b' also appear in '--exclude'`. The user-visible error line is `Error: Invalid value for '--include': values 'a', 'b' also appear in '--exclude'`.

## Examples
```python
import click
from click.testing import CliRunner


@click.command()
@click.option("--include", multiple=True, disjoint_with="exclude")
@click.option("--exclude", multiple=True)
def cli(include, exclude):
    click.echo(f"{include} {exclude}")


result = CliRunner().invoke(cli, ["--include", "a"])
assert result.exit_code == 0
assert result.output == "('a',) ()\n"
```

```python
import click
from click.testing import CliRunner


@click.command()
@click.option("--include", multiple=True, disjoint_with="exclude")
@click.option("--exclude", multiple=True)
def cli(include, exclude):
    click.echo(f"{include} {exclude}")


result = CliRunner().invoke(cli, ["--include", "a", "--exclude", "a"])
assert result.exit_code == 2
assert result.output == (
    "Usage: cli [OPTIONS]\n"
    "Try 'cli --help' for help.\n"
    "\n"
    "Error: Invalid value for '--include': value 'a' also appears in '--exclude'\n"
)
```

## Constraints
- Code that does not use `disjoint_with` must retain its existing behavior.
- Existing multiple-option parsing, help output, error formatting, and error messages must remain unchanged when no overlap relationship is declared.
- Do not add dependencies; use only the Python standard library.
