# Sorted Options in Help Output

## Summary
Commands can opt in to displaying their option help records in alphabetical order. This makes help easier to scan when a command has many options, while preserving the existing declaration order by default. Groups can use the same setting for their own options.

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

`sort_options` is a boolean setting accepted by `Command`. Set it to `True` to sort option help records; its default, `False`, preserves declaration order. `Group` accepts this setting as a keyword through `**kwargs` and passes it to `Command`.

## Behaviour
1. When `sort_options` is `False`, options appear in the same order as before this feature, including the default declaration order.
2. When `sort_options` is `True`, the option help records in the command’s Options section are ordered alphabetically by each option’s first declared option string. Comparison is case-sensitive.
3. If two options have the same first declared option string, their relative order remains the order in which they were declared.
4. The automatically added `--help` option participates in sorting when automatic help is enabled and it has a help record.
5. Parameters that do not produce a help record remain omitted. They do not affect the ordering of records that are displayed.
6. Arguments are not sorted as options and remain subject to the existing argument help behavior.
7. Sorting affects only the current command’s Options section. For a group, the group’s own options are sorted, but its command list is not reordered.
8. Sorting changes only the order of option help records. The wording, formatting, and contents of each record remain unchanged.
9. When no option help records exist, no Options section is added, as before.
10. The setting applies whenever help is formatted, including help requested through the automatically added `--help` option.

## Errors
- No new errors.

## Examples
```python
from click import Command, Option
from click.testing import CliRunner

command = Command(
    "tool",
    params=[
        Option(["--zulu"], help="Zulu option."),
        Option(["--alpha"], help="Alpha option."),
    ],
    sort_options=True,
)

result = CliRunner().invoke(command, ["--help"])

assert result.exit_code == 0
assert result.output == (
    "Usage: tool [OPTIONS]\n"
    "\n"
    "Options:\n"
    "  --alpha TEXT  Alpha option.\n"
    "  --help        Show this message and exit.\n"
    "  --zulu TEXT   Zulu option.\n"
)
```

## Constraints
- Code that does not pass `sort_options=True` must retain byte-for-byte identical help output.
- Existing help record contents, help formatting, and error messages must remain unchanged.
- The change must not add dependencies; use only the Python standard library.
