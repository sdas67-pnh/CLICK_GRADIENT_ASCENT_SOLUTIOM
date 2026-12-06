# Group default command

## Summary
Allow a group to select a named subcommand when the user does not supply one. This is useful when a CLI has a natural primary action that should run without requiring users to type its subcommand name. Groups that do not configure a default command retain their existing behavior.

## API
```python
from click import Group, group

class Group:
    def __init__(
        self,
        name=None,
        commands=None,
        invoke_without_command=False,
        no_args_is_help=None,
        subcommand_metavar=None,
        chain=False,
        result_callback=None,
        default_command=None,
        **kwargs,
    ):
        ...

def group(name=None, cls=None, **attrs):
    ...
```

`default_command` is an optional string naming the subcommand to select when no subcommand name is supplied. `None` disables the feature. The `group` decorator accepts `default_command` as a keyword argument and passes it to the group it creates, for example `@click.group(default_command="run")`. The name is resolved using the group’s normal subcommand lookup.

## Behaviour
1. When `default_command` is `None`, group dispatch and no-argument behavior are unchanged.
2. When `default_command` is set and `no_args_is_help` is omitted, the group’s `no_args_is_help` setting defaults to `False`, regardless of `invoke_without_command`.
3. When the group has no subcommand name after parsing its own options, it selects `default_command` and dispatches it as though that name had been supplied. The default subcommand receives the remaining arguments and runs with the same context and callback behavior it would have had if the user had typed its name.
4. An explicitly supplied subcommand name always takes precedence over `default_command`. If the supplied name is not found, normal unknown-command behavior applies; the default is not used as a fallback.
5. If `default_command` cannot be found when it is needed, the group raises `click.NoSuchCommand` for that name. The error is raised at invocation time, so commands registered after group creation can satisfy the setting.
6. If `no_args_is_help=True` is explicitly set and the group is invoked with no arguments, help is shown instead of dispatching the default command. If any arguments are supplied, the default-command rules apply when no subcommand name remains after the group’s own options are parsed.
7. The default command does not change the group’s help text, listed subcommands, or help-option handling. Explicitly requesting help continues to show the group’s help.

## Errors
- When the configured default command is needed but cannot be found, raise `click.NoSuchCommand`. For a default command named `run`, the exception message is `No such command 'run'.` and the user-facing error line is `Error: No such command 'run'.` For other names, normal unknown-command formatting uses the configured name.

## Examples
```python
import click
from click.testing import CliRunner

@click.group(default_command="run")
def cli():
    pass

@cli.command()
@click.argument("name")
def run(name):
    click.echo(f"Hello, {name}!")

result = CliRunner().invoke(cli, ["Ada"])

assert result.exit_code == 0
assert result.output == "Hello, Ada!\n"
```

## Constraints
- Code that does not use `default_command` must retain its existing dispatch behavior, help output, and error messages.
- A configured default command must not add or change help text or the displayed list of subcommands.
- Do not add dependencies; use only the standard library and existing Click behavior.
