# Sorted options in help output

## Summary
Add an opt-in setting that alphabetizes the option records in a command’s help output. This helps users scan commands with many options while preserving the existing declaration order for commands that do not enable the setting. Groups use the same setting for their own help output.

## API
```python
click.Command(
    name,
    context_settings=None,
    callback=None,
    params=None,
    help=None,
    epilog=None,
    short_help=None,
    options_metavar="[OPTIONS]",
    add_help_option=True,
    no_args_is_help=False,
    hidden=False,
    deprecated=False,
    sort_options=False,
)

click.Group(
    name=None,
    commands=None,
    invoke_without_command=False,
    no_args_is_help=None,
    subcommand_metavar=None,
    chain=False,
    result_callback=None,
    **kwargs,
)

click.command(name=None, cls=None, **attrs)
click.group(name=None, cls=None, **attrs)
```

`sort_options` is a boolean setting. When enabled, it sorts the option records in that command’s help output; when omitted, it defaults to `False`. Pass it to `Group` through `**kwargs`. The `command` and `group` decorators accept it as an attribute keyword and pass it to the command they create.

## Behaviour
1. With `sort_options=True`, sort the records shown in the command’s Options section by the first option spelling displayed in each record, in case-sensitive lexicographic order.
2. Determine the sort key from the first individual option spelling in the displayed record. For example, a record beginning `-v, --verbose` sorts by `-v`.
3. If records have equal sort keys, retain their relative order from before sorting.
4. Sort only records that would otherwise be written in the Options section. Parameters that do not produce a help record remain omitted and do not affect ordering.
5. When the automatic help option is enabled, its record participates in sorting like any other option record. This also applies when help option names have been customized.
6. With `sort_options=False`, preserve the existing record order exactly, including the existing placement of the automatic help option.
7. A Group’s setting applies to that group’s own options. It does not change the setting or help output of its registered child commands.
8. The setting affects help output only. It does not change option parsing, invocation, or completion behaviour.

## Errors
- No new errors.

## Examples
```python
import click
from click.testing import CliRunner

command = click.Command(
    "cli",
    params=[
        click.Option(["--zebra"], is_flag=True),
        click.Option(["--alpha"], is_flag=True),
    ],
    sort_options=True,
)

result = CliRunner().invoke(command, ["--help"])

assert result.exit_code == 0
assert result.output == (
    "Usage: cli [OPTIONS]\n"
    "\n"
    "Options:\n"
    "  --alpha\n"
    "  --help  Show this message and exit.\n"
    "  --zebra\n"
)
```

```python
import click
from click.testing import CliRunner

command = click.Command(
    "cli",
    params=[
        click.Option(["--zebra"], is_flag=True),
        click.Option(["--alpha"], is_flag=True),
    ],
)

result = CliRunner().invoke(command, ["--help"])

assert result.exit_code == 0
assert result.output == (
    "Usage: cli [OPTIONS]\n"
    "\n"
    "Options:\n"
    "  --zebra\n"
    "  --alpha\n"
    "  --help  Show this message and exit.\n"
)
```

## Constraints
- Commands that do not enable `sort_options` must retain byte-for-byte identical help output, including existing error messages and help formatting.
- Do not change option parsing, parameter declaration order, or the help output of child commands when setting the option on a Group.
- Add no dependencies; use only the standard library.
