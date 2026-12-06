# Delimiter splitting for multiple options

## Summary
Add an optional delimiter to options configured with `multiple=True`. Each supplied option value can then provide several values, which Click converts individually and collects in order. This is useful when users want to provide a compact, delimited value as well as repeat the option.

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

`split` is either `None` or a non-empty string delimiter. When set, it separates each supplied value before type conversion. The `option` decorator accepts `split` as a keyword argument and forwards it to the option class constructor.

## Behaviour
1. With `split=None`, option parsing, type conversion, defaults, and help output are unchanged.
2. A non-`None` `split` is valid only when `multiple=True` and the option takes values rather than acting as a flag or count option.
3. For each value supplied on the command line, Click splits the value on the exact delimiter before converting the resulting pieces with the option’s configured type.
4. Pieces from repeated command-line occurrences are concatenated in command-line order. The callback receives the resulting tuple, as it does for other `multiple=True` options.
5. Splitting does not trim whitespace. Delimiters may contain more than one character.
6. Empty pieces are preserved, including pieces at the beginning or end. Splitting an empty value produces one empty piece.
7. For an environment-variable value, Click splits the value on the configured delimiter and converts each piece. An empty but set environment-variable value produces one empty piece. Existing environment-variable selection rules remain unchanged.
8. Defaults are not split; they retain the existing `multiple=True` default handling and type conversion.
9. Splitting applies independently on each invocation and does not change the option configuration.

## Errors
- When `split` is neither `None` nor a string, option construction raises `TypeError` with the exact message `split must be a string`.
- When `split` is an empty string, option construction raises `ValueError` with the exact message `split delimiter must not be empty`.
- When `split` is set and `multiple` is false, option construction raises `TypeError` with the exact message `split requires multiple=True`.
- When `split` is set on a flag or count option with `multiple=True`, option construction raises `TypeError` with the exact message `split requires a value-taking option`.
- If more than one configuration error applies, validation occurs in this order: type, empty delimiter, `multiple`, then value-taking option.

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
- Code that does not set `split` must retain its existing option behavior, help output, and error messages.
- Existing `multiple=True` value collection and type conversion remain unchanged except that split pieces are converted individually.
- Add no dependencies beyond the Python standard library.
