# Option disjoint_with value overlap

## Summary
Add a way to declare that the converted values of one multiple option must not overlap those of another multiple option. This lets command authors prevent users from assigning the same value to two mutually exclusive collections. Commands that do not use this feature retain their existing behavior.

## API
```python
import click

class click.Option:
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
    ): ...

def click.option(*param_decls, cls=None, **attrs): ...
```

`disjoint_with` is the `name` of another option on the same command whose values must not overlap this option’s values. It defaults to `None`, which disables the rule. The name is case-sensitive and refers to the option’s parameter name, not its command-line spelling; for example, `exclude` refers to an option declared as `--exclude`. The referenced parameter must be a different `click.Option` with `multiple=True`. The `click.option` decorator accepts `disjoint_with` as a keyword argument and passes it to the option.

## Behaviour
1. `disjoint_with=None` disables the feature. When it is set, the option itself must have `multiple=True`.
2. At the start of `Command.parse_args`, resolve each configured reference against the command’s declared parameters. The reference must match exactly one other parameter by its parameter name, and that parameter must be a `click.Option` with `multiple=True`. References do not resolve against a parent command or group.
3. A configured reference is checked on every parse, including parses for help and resilient parsing. If parsing completes normally, check overlaps after Click has successfully parsed and processed the command’s parameters. Do not check overlaps if parsing exits early for an eager option such as help or version, or if the context is in resilient parsing mode.
4. Compare the values after Click’s normal type conversion. Values obtained from the command line, environment variables, or defaults all count; an empty resulting collection contributes no values.
5. Compare values using equality. Report each overlapping value only once, in the order it first occurs in this option’s values. Do not report an error if either collection is empty or if there are no equal values.
6. For one overlapping value, the `BadParameter` message is `value {repr(value)} also appears in {label}`. For several, it is `values {repr(value1)}, {repr(value2)} also appear in {label}`, continuing in this option’s first-occurrence order. Here, `label` is the referenced option’s standard error hint: its declared option spellings in single quotes, joined with ` / ` when there is more than one spelling.
7. Raise `click.BadParameter` with `param` set to the option on which `disjoint_with` is declared and `ctx` set to the current context. Click’s normal `BadParameter` formatting supplies the current option’s label in the user-visible error.
8. If more than one configured rule has an overlap, report the first one in the command’s parameter declaration order.

## Errors
- If `disjoint_with` is not `None` and is not a string, raise `TypeError` during option construction with the exact message `disjoint_with must be a string or None.`
- If `disjoint_with` is set on an option without `multiple=True`, raise `TypeError` during option construction with the exact message `disjoint_with requires multiple=True.`
- If a reference is missing, matches more than one parameter, names the option itself, or names a parameter that is not a multiple option, raise `TypeError` during parsing with the exact message `disjoint_with must refer to another multiple option.`
- If values overlap, raise `click.BadParameter`. The message follows Behaviour rule 6. For example, when `--include` overlaps `--exclude` on the value `a`, the message is `value 'a' also appears in '--exclude'`, and the user sees `Error: Invalid value for '--include': value 'a' also appears in '--exclude'`. When the overlaps are `a` and `b`, the message is `values 'a', 'b' also appear in '--exclude'`.

## Examples
```python
import click
from click.testing import CliRunner

@click.command(name="cli")
@click.option("--include", multiple=True, disjoint_with="exclude")
@click.option("--exclude", multiple=True)
def cli(include, exclude):
    pass

result = CliRunner().invoke(
    cli, ["--include", "a", "--exclude", "a"]
)

assert result.exit_code == 2
assert result.output == (
    "Usage: cli [OPTIONS]\n"
    "Try 'cli --help' for help.\n"
    "\n"
    "Error: Invalid value for '--include': value 'a' also appears in '--exclude'\n"
)
```

```python
import click
from click.testing import CliRunner

@click.command(name="cli")
@click.option("--include", multiple=True, disjoint_with="exclude")
@click.option("--exclude", multiple=True)
def cli(include, exclude):
    pass

result = CliRunner().invoke(
    cli, ["--include", "a", "--include", "b", "--exclude", "b"]
)

assert result.exit_code == 2
assert result.output == (
    "Usage: cli [OPTIONS]\n"
    "Try 'cli --help' for help.\n"
    "\n"
    "Error: Invalid value for '--include': value 'b' also appears in '--exclude'\n"
)
```

## Constraints
- Code that does not set `disjoint_with` must behave exactly as it does today, including existing parsing, help output, and error messages.
- Multiple options without this feature are unaffected.
- Existing Click error formatting and exit codes remain unchanged; overlap errors use the normal `BadParameter` formatting and exit code.
- Add no dependencies; use only the Python standard library.
