



# Option disjoint_with value overlap

## Summary
Add an option-level rule that prevents a `multiple=True` option from sharing values with another `multiple=True` option. This lets command authors reject overlapping selections while still allowing either option to be empty.

## API
```python
from click import Option, option

class Option:
    def __init__(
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
        disjoint_with: str | None = None,
        count=False,
        allow_from_autoenv=True,
        type=None,
        help=None,
        hidden=False,
        show_choices=True,
        show_envvar=False,
        deprecated=False,
        **attrs,
    )

def option(*param_decls, cls=None, **attrs)
```

`disjoint_with` is the `name` of another option parameter on the same command. Set it to `None` to disable this rule. The referenced parameter must be a different `Option` with `multiple=True`. The `option` decorator accepts `disjoint_with` as a keyword attribute and passes it to the option class.

## Behaviour
1. A non-`None` `disjoint_with` is permitted only when the declaring option has `multiple=True`.
2. Resolve `disjoint_with` against the names of parameters declared on the same command. Do not resolve it against option spellings, parent commands, or parameters on other commands. A reference must identify exactly one different `Option`, and that option must have `multiple=True`.
3. Validate the reference whenever normal parsing reaches the disjoint-value checks, even if either option has no values. Check configured options in the command’s parameter declaration order.
4. Compare the final values stored for the two options after normal parameter processing, including type conversion and callbacks. Values from the command line, environment variables, default maps, and declared defaults all count. `None` and an empty sequence count as having no values; an empty string supplied as a value counts as one value.
5. If either option has no values, do not raise an overlap error.
6. Compare values using Python equality. Report each distinct overlapping value once, in the order it first occurs in the declaring option’s values. Render each reported value using its Python `repr`.
7. For one overlapping value, the `BadParameter` message is `value <repr> also appears in '<referenced-option-spelling>'`. For several, it is `values <repr>, <repr>, ... also appear in '<referenced-option-spelling>'`. The referenced option spelling is its first long option spelling, if it has one; otherwise it is its first declared option spelling.
8. Raise `BadParameter` with `param` set to the declaring option and `ctx` set to the current context. The normal `BadParameter` formatting supplies the declaring option’s hint and any applicable environment-variable information.
9. Help output remains unchanged. Invoking the help option displays help without reporting disjoint-value overlaps or invalid references.

## Errors
- When `disjoint_with` is neither a string nor `None`, construction raises `TypeError` with the exact message `disjoint_with must be a string or None.`
- When `disjoint_with` is not `None` and the declaring option does not have `multiple=True`, construction raises `TypeError` with the exact message `disjoint_with can only be used with multiple=True.`
- During normal parsing, when no parameter on the command has the referenced name, raise `TypeError` with the exact message `disjoint_with refers to an option that does not exist on this command.`
- During normal parsing, when the referenced name matches more than one parameter, raise `TypeError` with the exact message `disjoint_with must refer to a uniquely named option.`
- During normal parsing, when the reference identifies the declaring option itself, raise `TypeError` with the exact message `disjoint_with must refer to another option, not this option.`
- During normal parsing, when the reference identifies a parameter that is not an `Option`, raise `TypeError` with the exact message `disjoint_with must refer to another Option.`
- During normal parsing, when the referenced option does not have `multiple=True`, raise `TypeError` with the exact message `The option named by disjoint_with must have multiple=True.`
- When there is one overlapping value, raise `BadParameter`. For example, for the declaring option `--include`, referenced option `--exclude`, and overlap `'a'`, the message is `value 'a' also appears in '--exclude'`; the user sees `Error: Invalid value for '--include': value 'a' also appears in '--exclude'`.
- When there are several distinct overlapping values, raise `BadParameter`. For example, for the declaring option `--include`, referenced option `--exclude`, and overlaps `'a'` and `'b'`, the message is `values 'a', 'b' also appear in '--exclude'`; the user sees `Error: Invalid value for '--include': values 'a', 'b' also appear in '--exclude'`.

## Examples
```python
import click
from click.testing import CliRunner

@click.command()
@click.option("--include", multiple=True, disjoint_with="exclude")
@click.option("--exclude", multiple=True)
def cli(include, exclude):
    click.echo(f"{include[0]}|{exclude[0]}")

result = CliRunner().invoke(
    cli, ["--include", "red", "--exclude", "blue"]
)
assert result.exit_code == 0
assert result.output == "red|blue\n"
```

```python
import click
from click.testing import CliRunner

@click.command()
@click.option("--include", multiple=True, disjoint_with="exclude")
@click.option("--exclude", multiple=True)
def cli(include, exclude):
    pass

result = CliRunner().invoke(
    cli,
    [
        "--include", "a",
        "--include", "b",
        "--exclude", "b",
        "--exclude", "a",
    ],
)
assert result.exit_code == 2
assert result.output == (
    "Usage: cli [OPTIONS]\n"
    "Try 'cli --help' for help.\n"
    "\n"
    "Error: Invalid value for '--include': values 'a', 'b' also appear in '--exclude'\n"
)
```

## Constraints
- When `disjoint_with` is not used, existing option parsing, help output, and error messages must remain exactly as they are.
- Existing multiple options without this rule are unaffected.
- Do not add dependencies; use only the standard library.
