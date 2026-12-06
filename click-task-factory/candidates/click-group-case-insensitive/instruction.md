# Case-Insensitive Group Subcommand Lookup

## Summary
Add an option to `click.Group` that allows subcommands to be selected without regard to letter case. This is useful when users may type command names with different capitalization. The default remains case-sensitive, preserving existing dispatch behavior unless the option is enabled.

## API
```python
from click import Group

Group(
    name: str | None = None,
    commands: cabc.MutableMapping[str, Command] | cabc.Sequence[Command] | None = None,
    case_sensitive: bool = True,
    invoke_without_command: bool = False,
    no_args_is_help: bool | None = None,
    subcommand_metavar: str | None = None,
    chain: bool = False,
    result_callback: t.Callable[..., t.Any] | None = None,
    **kwargs: t.Any,
) -> None
```

`case_sensitive` controls how this group looks up registered subcommand names. When `True`, lookup is case-sensitive. When `False`, lookup also considers names equal after lower-casing.

## Behaviour
1. `case_sensitive` defaults to `True`. With that default, subcommand lookup continues to use exact registered names only.
2. When `case_sensitive=False`, lookup first checks for an exact registered name. An exact match is selected even if other registered names differ only by case.
3. If there is no exact match and `case_sensitive=False`, compare the requested name and registered names after lower-casing them. If exactly one registered name matches, select its command.
4. If more than one registered name matches after lower-casing, raise `click.UsageError`. The message uses the requested spelling and lists the matching registered names in the order they appear in the group’s command mapping, separated by comma and space.
5. If no name matches, return `None` from `get_command`. Normal command invocation then reports the usual `NoSuchCommand` error.
6. Matching uses the names in the group’s command mapping. It does not change the registered names shown in help output.
7. The selected command is invoked with the group’s existing dispatch behavior. Case-insensitive lookup does not rewrite the registered name or alter other command parsing.
8. `case_sensitive` must be a `bool`. Any other value raises `TypeError` when the group is constructed.

## Errors
- When `case_sensitive` is not a `bool`, construction raises `TypeError` with the exact message `case_sensitive must be a bool.` This is a programming error, not a command-line error.
- When case-insensitive lookup finds multiple matching registered names, it raises `click.UsageError`. The message begins with `Ambiguous command '` followed by the requested name, then `': matches '`, followed by the matching registered names joined with comma and space. For example, requesting `FOO` when the registered names are `Foo` and `foo` produces the message `Ambiguous command 'FOO': matches Foo, foo`. The user-facing error line for that example is `Error: Ambiguous command 'FOO': matches Foo, foo`.
- When no command matches, the existing `NoSuchCommand` behavior is unchanged. For example, an unknown name `foo` produces the message `No such command 'foo'.` and the user-facing error line `Error: No such command 'foo'.`

## Examples
```python
import click
from click.testing import CliRunner

hello = click.Command("Hello", callback=lambda: click.echo("hello"))
cli = click.Group("cli", commands=[hello], case_sensitive=False)

result = CliRunner().invoke(cli, ["HELLO"])

assert result.exit_code == 0
assert result.output == "hello\n"
```

## Constraints
- Omitting `case_sensitive`, or setting it to `True`, must preserve exact-name dispatch and existing error messages.
- Existing group help output and registered command-name display must not change.
- The feature must not change behavior for code that does not use `case_sensitive=False`.
- Do not add dependencies; use only the Python standard library.
