# Delimiter splitting for multiple options

## Summary
Add an optional delimiter to multiple-value options so one option occurrence can supply several values. Click splits each occurrence before converting its values, then returns the converted values in occurrence order. This is useful when users want to provide a list of values in a single option argument.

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
)

option(*param_decls, cls=None, **attrs)
```

`split` is a string delimiter. `None` disables splitting. The `option` decorator accepts `split` as a keyword attribute and forwards it to the option it creates.

## Behaviour
1. `split=None` disables delimiter splitting and preserves existing option behaviour.
2. A non-`None` `split` requires `multiple=True`.
3. For a valid split option, each string value occurrence is split on the exact delimiter before type conversion. Splitting uses every occurrence of the delimiter, does not trim whitespace, and preserves empty pieces, including leading, adjacent, and trailing empty pieces.
4. Each resulting piece is converted using the option’s configured type. The final value is a tuple, in command-line occurrence order and then piece order. For example, with `type=str`, `--tag a,b --tag c` produces `("a", "b", "c")`.
5. A value supplied as an empty string produces one empty piece. For example, `--tag ""` produces `("",)`.
6. Splitting applies to string values supplied to the option, including values supplied through an environment variable, a default, or a prompt. Non-string values are passed through to the option’s normal type conversion without splitting.
7. Each occurrence must consume exactly one value. A split option with `nargs` other than 1 is invalid.
8. A split option must consume values rather than act as a flag or count option. Splitting is not performed on flag values.
9. The decorator’s `split` keyword has the same validation and behaviour as `Option`’s `split` parameter.

## Errors
- When `split` is an empty string at option construction, raise `ValueError` with the exact message `split delimiter must not be empty`.
- When `split` is not a string or `None` at option construction, raise `TypeError` with the exact message `split must be a string or None`.
- When `split` is non-`None` and `multiple` is not `True` at option construction, raise `TypeError` with the exact message `split requires multiple=True`.
- When a split option is configured with `nargs` other than 1, raise `TypeError` with the exact message `split requires nargs=1`.
- When a split option is configured as a flag or count option, raise `TypeError` with the exact message `split requires a value-taking option`.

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

## Constraints
- When `split` is not used, existing option parsing, multiple-value behaviour, type conversion, help output, and error messages must remain unchanged.
- Multiple-value options continue to return tuples.
- Do not add dependencies; use only the Python standard library.
