# Case-Insensitive Group Subcommand Lookup

## Summary
Groups can optionally find subcommands without regard to the casing of the name typed by the user. This is useful when users may capitalize a subcommand differently from its registered name. Exact command-name matches always take precedence, and case-sensitive lookup remains the default.

## API
```python
from click import Group

Group(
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

`case_sensitive` is a boolean that controls fallback subcommand lookup. When `False`, a name with no exact match is compared to registered command names using lowercase forms.

## Behaviour
1. `case_sensitive` defaults to `True`. With this default, subcommand lookup continues to require an exact match.
2. With `case_sensitive=False`, lookup first checks for an exact command-name match. If one exists, it is returned even if other registered names differ only by case.
3. If there is no exact match and `case_sensitive=False`, lookup compares the lowercased requested name with the lowercased registered command names. Matching uses Python string `lower()` semantics.
4. If exactly one registered name matches that comparison, its command is returned and normal group dispatch continues.
5. If multiple registered names match and none is an exact match, lookup raises `click.UsageError`. The message contains the requested name followed by the matching registered names in the order they appear in the group’s command mapping, separated by comma and space.
6. If no registered name matches, lookup returns `None`. The group’s existing dispatch behavior then reports the usual `NoSuchCommand` error for the requested name.
7. Matching uses the current command mapping each time lookup occurs. Registration names are not changed, and help output continues to display registered names with their original casing.
8. An empty requested name is looked up by the same rules as any other name.
9. A subclass that overrides `get_command` continues to use its own lookup behavior. This option changes the lookup behavior of `Group.get_command`; it does not impose case-insensitive lookup on such overrides.

## Errors
- When a request has no exact match and matches more than one registered command with `case_sensitive=False`, `click.UsageError` is raised. The message is formed from `Ambiguous command '` + the requested name + `': matches ` + the matching registered names in command-mapping order, joined by `, `. For example, when the requested name is `BUILD` and the matching registered names are `build` and `Build`, the exact message is `Ambiguous command 'BUILD': matches build, Build`. The user-facing `Error:` line for that example is `Error: Ambiguous command 'BUILD': matches build, Build`.

## Examples
```python
import click
from click.testing import CliRunner

cli = click.Group(
    "cli",
    commands={
        "build": click.Command(
            "build", callback=lambda: click.echo("ran build")
        )
    },
    case_sensitive=False,
)

result = CliRunner().invoke(cli, ["BUILD"])

assert result.exit_code == 0
assert result.output == "ran build\n"
```

```python
import click
from click.testing import CliRunner

cli = click.Group(
    "cli",
    commands={
        "build": click.Command("build"),
        "Build": click.Command("Build"),
    },
    case_sensitive=False,
)

result = CliRunner().invoke(cli, ["BUILD"])

assert result.exit_code == 2
assert "Error: Ambiguous command 'BUILD': matches build, Build\n" in result.output
```

## Constraints
- Code that does not set `case_sensitive` must retain exact-match dispatch and all existing error messages.
- Exact matches must continue to take precedence when case-insensitive lookup is enabled.
- Existing command registration, dispatch, and help output must remain unchanged apart from the lookup behavior specified here.
- Do not add dependencies; use only the Python standard library.
