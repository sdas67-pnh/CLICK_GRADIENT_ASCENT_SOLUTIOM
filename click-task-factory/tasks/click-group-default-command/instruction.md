# Group default command

## Summary
Allow a group to select a named subcommand when the user does not select one explicitly. This is useful for command-line tools that have a natural primary action they want to run when invoked without a subcommand. Groups without a configured default retain their existing behavior.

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

`default_command` is the name of the subcommand to select when no subcommand is supplied. It may be `None`, which disables default-command dispatch. The `group` decorator accepts `default_command` as a keyword in `attrs` and passes it to the group class.

## Behaviour
1. When `default_command` is a string and no subcommand is selected after the group has parsed its own options, the group selects the command with that name and invokes it as though its name had been supplied. The selected command receives the remaining arguments normally; because no subcommand token was supplied, there are no remaining command-line arguments for it.
2. The default is used only when no subcommand is selected. An explicitly supplied subcommand is resolved and invoked normally; an unknown explicit subcommand does not fall back to the default.
3. Selecting the default sets the group context’s `invoked_subcommand` to the default name and runs the group callback and selected subcommand callback in the same order as for an explicitly selected subcommand.
4. If the default name is not present in the group, attempting to use it raises the same `NoSuchCommand` error as an unknown explicitly supplied subcommand.
5. When `default_command` is set and `no_args_is_help` is `None`, the group behaves as though `no_args_is_help=False`, regardless of `invoke_without_command`.
6. When `default_command` is set and `no_args_is_help=True`, help is shown instead of selecting the default if no subcommand is selected. This explicit setting takes precedence over default dispatch.
7. When `no_args_is_help=False`, the default is selected if no subcommand is selected.
8. The group’s own options are parsed before deciding whether a subcommand was selected. Options such as `--help` retain their normal behavior and display help rather than selecting the default.
9. If `default_command` is `None`, the group’s `no_args_is_help` default and all no-subcommand behavior remain unchanged.
10. The default command is not added to help text or command listings. Help output continues to describe the group’s registered commands normally.
11. In a chained group, the default is selected as the sole command when no subcommand is selected. Explicitly selected chained commands retain their normal behavior.

## Errors
- When the default name is not registered in the group and no subcommand is selected, the exception is `click.NoSuchCommand` with message `No such command 'run'.` when `default_command` is `run`. The user sees `Error: No such command 'run'.` on the `Error:` line.

## Examples
```python
import click
from click.testing import CliRunner


@click.group(default_command="run")
def cli():
    pass


@cli.command()
def run():
    click.echo("running")


result = CliRunner().invoke(cli, [])
assert result.exit_code == 0
assert result.output == "running\n"
```

```python
import click
from click.testing import CliRunner


@click.group(default_command="run", no_args_is_help=True)
def cli():
    pass


@cli.command()
def run():
    click.echo("running")


result = CliRunner().invoke(cli, [])
assert result.exit_code == 0
assert result.output.startswith("Usage:")
assert "running\n" not in result.output
```

## Constraints
- With `default_command=None`, preserve existing no-argument behavior, subcommand dispatch, help output, and error messages exactly.
- Do not change behavior for code that does not configure `default_command`.
- Do not add dependencies; use only the Python standard library and existing Click functionality.
