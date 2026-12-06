# Group default subcommand

## Summary
Add an optional default subcommand to `click.Group` and the `click.group` decorator. When a group has no subcommand to dispatch, it runs the configured default command as though its name had been supplied. This lets a group provide a useful action for a bare invocation while retaining explicit control over no-argument help behavior.

## API
```python
from click import Group, group

Group(
    name=None,
    commands=None,
    invoke_without_command=False,
    no_args_is_help=None,
    subcommand_metavar=None,
    chain=False,
    result_callback=None,
    default_command=None,
    **kwargs,
)

group(name=None, cls=None, **attrs)
```

`default_command` is a string naming a subcommand registered on the group, or `None` to disable default-command dispatch. It is accepted by `click.group` through `**attrs` and passed to the group class.

## Behaviour
1. When `default_command` is `None`, the group behaves exactly as it does today, including its existing `no_args_is_help` default.
2. When `default_command` is a string and `no_args_is_help` is `None`, the group’s effective `no_args_is_help` value is `False`, regardless of `invoke_without_command`.
3. An explicitly supplied `no_args_is_help=True` takes precedence for a bare invocation with no command-line arguments: the group displays its usual help instead of invoking the default command.
4. If a subcommand name is supplied, the group dispatches to that subcommand; it does not invoke the default command. This includes invocations where group options precede the explicit subcommand.
5. If no subcommand name is supplied and the explicit no-argument help rule in item 3 does not apply, the group dispatches to the command named by `default_command`. Group options are parsed as usual, and any arguments remaining for the subcommand are passed to it as they would be during ordinary subcommand dispatch.
6. Default-command dispatch uses the group’s ordinary subcommand dispatch behavior, including setting the invoked subcommand name and applying the group’s result callback as it normally would.
7. The default command is looked up when the group is invoked, not when it is constructed. If it is not registered, invocation raises the same `NoSuchCommand` error as an explicit request for that command.
8. Setting `default_command` does not add or rename commands, or change the group’s help listing. An explicit help option continues to display the group’s usual help.

## Errors
- When the configured default command is not registered and the group attempts to dispatch to it, raise `click.NoSuchCommand`. With `default_command="run"` and no close-match suggestions, the exception message is `No such command 'run'.` and the user-visible error line is `Error: No such command 'run'.` If the ordinary lookup for that name produces suggestions, preserve the usual `NoSuchCommand` suggestion behavior.

## Examples
```python
import click
from click.testing import CliRunner

@click.group(default_command="run")
def cli():
    pass

@cli.command()
def run():
    click.echo("ran")

result = CliRunner().invoke(cli, [])
assert result.exit_code == 0
assert result.output == "ran\n"
```

```python
import click
from click.testing import CliRunner

@click.group(default_command="run")
def cli():
    pass

@cli.command()
def run():
    click.echo("default")

@cli.command()
def other():
    click.echo("explicit")

result = CliRunner().invoke(cli, ["other"])
assert result.exit_code == 0
assert result.output == "explicit\n"
```

## Constraints
- Groups that do not use `default_command`, including groups with `default_command=None`, must retain their existing dispatch, help, and error behavior.
- Existing help output and error messages must remain unchanged when the feature does not select a default command.
- Explicit `no_args_is_help=True` must continue to show help for a bare invocation even when a default command is configured.
- Add no dependencies beyond the Python standard library.
