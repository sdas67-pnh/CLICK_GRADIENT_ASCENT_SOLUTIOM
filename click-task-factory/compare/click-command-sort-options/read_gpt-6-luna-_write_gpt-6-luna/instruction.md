# Sorted options in help output

## Summary
Add an opt-in setting that sorts a command’s option records alphabetically in its help output. This lets users present options in a predictable order without changing the order in which parameters are declared or processed. The setting also applies to groups for the group’s own options.

## API
```python
from click import Command, Group

Command(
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

Group(
    name=None,
    commands=None,
    invoke_without_command=False,
    no_args_is_help=None,
    subcommand_metavar=None,
    chain=False,
    result_callback=None,
    **kwargs,
)
```

`sort_options` is a `Command` setting. `False` preserves the existing parameter order in help output; `True` sorts included option help records by their first option string. `Group` accepts this setting through `**kwargs` and applies it to the group itself.

## Behaviour
1. With `sort_options=False`, option help records remain in their existing order. This is the default.
2. With `sort_options=True`, included option help records are ordered by the first option string shown for each option. For example, the first option string for an option displayed as `-v, --verbose` is `-v`.
3. Sorting is case-sensitive and uses ordinary lexicographic string order. If two records have the same first option string, their existing relative order is preserved.
4. Sorting changes only help-record order. It does not change parameter declaration order, parameter processing order, or option behavior.
5. Records omitted by existing help formatting rules remain omitted. In particular, an option with no help record is omitted, and arguments are not included in the Options section.
6. The automatically added `--help` option participates in sorting when it is present. If `add_help_option=False`, it is absent and does not participate.
7. The Options section is still omitted when there are no records to display.
8. For a `Group`, `sort_options` sorts the group’s own option records only. It does not change the order of its subcommands or set the setting on child commands.

## Errors
- No new errors.

## Examples
```python
import click
from click.testing import CliRunner

cli = click.Command(
    "cli",
    params=[
        click.Option(["--zebra"], help="Zebra."),
        click.Option(["--alpha"], help="Alpha."),
    ],
    sort_options=True,
)

result = CliRunner().invoke(cli, ["--help"])

assert result.exit_code == 0
assert result.output == (
    "Usage: cli [OPTIONS]\n"
    "\n"
    "Options:\n"
    "  --alpha TEXT  Alpha.\n"
    "  --help        Show this message and exit.\n"
    "  --zebra TEXT  Zebra.\n"
)
```

```python
import click
from click.testing import CliRunner

cli = click.Command(
    "cli",
    params=[
        click.Option(["--zebra"], help="Zebra."),
        click.Option(["--alpha"], help="Alpha."),
    ],
)

result = CliRunner().invoke(cli, ["--help"])

assert result.exit_code == 0
assert result.output == (
    "Usage: cli [OPTIONS]\n"
    "\n"
    "Options:\n"
    "  --zebra TEXT  Zebra.\n"
    "  --alpha TEXT  Alpha.\n"
    "  --help        Show this message and exit.\n"
)
```

## Constraints
- Commands that do not enable `sort_options` must retain byte-for-byte identical help output.
- Existing help formatting, including option labels, descriptions, section headings, and omission rules, must not otherwise change.
- Sorting must not affect command invocation, parameter processing, or subcommand ordering.
- Do not add dependencies; use only the standard library.
