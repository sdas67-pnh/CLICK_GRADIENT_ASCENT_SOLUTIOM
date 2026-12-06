# Case-Insensitive Group Subcommand Lookup

## Summary
Add an optional `case_sensitive` setting to `click.Group` so a group can find subcommands without regard to letter case. This lets users invoke a command with a different capitalization while preserving exact-match behavior by default. If more than one registered subcommand matches the supplied name without regard to case, the group reports the ambiguity instead of choosing one.

## API
```python
click.Group(
    name=None,
    commands=None,
    invoke_without_command=False,
    no_args_is_help=None,
    subcommand_metavar=None,
    chain=False,
    result_callback=None,
    case_sensitive=True,
    **kwargs,
)
```

`case_sensitive` controls subcommand lookup: `True` requires an exact name match; `False` permits lookup by lower-cased name after checking for an exact match. It defaults to `True`.

The setting can also be passed through the group decorator, for example `@click.group(case_sensitive=False)`, because the decorator forwards keyword attributes to the group class.

## Behaviour
1. With the default `case_sensitive=True`, lookup requires an exact match. Existing dispatch behavior is unchanged.
2. With `case_sensitive=False`, lookup first checks for an exact name match. If one exists, that command is returned even if other registered names would also match without regard to case.
3. If there is no exact match and case-insensitive lookup is enabled, compare the supplied name and registered command names using Python’s lower-cased string values. If exactly one registered name matches, return its command.
4. If there is no exact match and more than one registered name matches, raise `click.UsageError`. List matching names in the order they appear in the group’s command mapping, separated by a comma and a space.
5. If there is no match, `get_command` returns `None`; normal group dispatch then reports the usual `NoSuchCommand`.
6. The lookup uses the group’s current command mapping, so commands added or replaced after group construction are considered on subsequent lookups.
7. Empty names are looked up like any other string: an exact empty-name match takes precedence; otherwise case-insensitive matching applies when enabled.
8. This setting does not change behavior when a group is invoked without a subcommand, including its existing help and `no_args_is_help` behavior.
9. The setting changes only subcommand lookup. It does not change option parsing, parameter handling, command names shown in help, or help output.
10. The ambiguity error applies to `Group` lookup. `CommandCollection` continues to use its existing source lookup behavior.

## Errors
- When case-insensitive lookup has no exact match and multiple registered names match, raise `click.UsageError`. For a supplied name of `FoO` and registered names `foo` followed by `FOO`, the exception message is exactly `Ambiguous command 'FoO': matches foo, FOO`. The user-visible `Error:` line is exactly `Error: Ambiguous command 'FoO': matches foo, FOO`.

## Examples
```python
import click
from click.testing import CliRunner

@click.group(case_sensitive=False)
def cli():
    pass

@cli.command()
def hello():
    click.echo("hello")

result = CliRunner().invoke(cli, ["HELLO"])
assert result.exit_code == 0
assert result.output == "hello\n"
```

```python
import click
from click.testing import CliRunner

cli = click.Group(name="cli", case_sensitive=False)
cli.add_command(click.Command("foo", callback=lambda: None))
cli.add_command(click.Command("FOO", callback=lambda: None))

result = CliRunner().invoke(cli, ["FoO"])
assert result.exit_code == 2
assert result.output == (
    "Usage: cli [OPTIONS] COMMAND [ARGS]...\n"
    "Try 'cli --help' for help.\n"
    "\n"
    "Error: Ambiguous command 'FoO': matches foo, FOO\n"
)
```

## Constraints
- Keep `case_sensitive=True` as the default, with exact-match dispatch and all existing error messages unchanged when the feature is not enabled.
- Do not change existing help output, command display names, or behavior for unknown subcommands.
- Add no dependencies; use only the standard library.
