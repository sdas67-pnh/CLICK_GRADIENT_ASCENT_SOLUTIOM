# Option one-of Group Requirement

## Summary

Add a way to declare that at least one option from a named group must be provided. This supports alternatives such as accepting either a user name or an access token without requiring both. Commands that do not use this feature retain their existing behavior.

## API

```python
from click import Option, option

Option.__init__(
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
    one_of: str | None = None,
    **attrs,
) -> None

option(*param_decls, cls=None, **attrs)
```

`one_of` is an optional, non-empty string naming the requirement group for this option. Passing it through `option(..., one_of="group")` has the same effect as passing it to `Option`. The `option` signature remains unchanged.

## Behaviour

1. An option with `one_of=None` is not part of a group. Options with the same non-`None` `one_of` value belong to the same group. Group names are case-sensitive and compared exactly; they are not stripped or normalized.
2. Group membership is scoped to one command. Options on a parent command and its subcommands are checked separately and do not form a shared group.
3. After the command has parsed its parameters, each group must have at least one option whose parameter source is neither `ParameterSource.DEFAULT` nor `ParameterSource.DEFAULT_MAP`. This check applies to hidden options as well as visible options.
4. A value supplied on the command line, through an environment variable, or through a prompt counts as provided. This remains true when the supplied value equals the option’s default. A default or default-map value does not count, even when it is non-empty.
5. An option’s declaration counts as provided even if its value is an empty string. Any type-conversion or validation error for that value occurs before the group requirement is checked.
6. An option with its own default, including a count option’s implicit default of zero, does not satisfy its group unless it was also provided from a source that counts.
7. A group containing only one option still requires that option to be provided.
8. Groups are checked in the order their first member appears in the command’s parameter declaration order. Within a group, options are listed in that same declaration order. Parsing order and the order in which the user supplies options do not affect either order.
9. Each option is represented in the missing-group message by its first declared long spelling, if it has one; otherwise, by its first declared option spelling. Aliases for the same option are not listed separately.
10. If multiple groups are missing, parsing fails on the first missing group in the order specified above.
11. The group check does not run during resilient parsing. Help output and help-option behavior are unchanged.

## Errors

- When `one_of` is an empty string or is not a string other than `None`, constructing the option raises `TypeError` with the exact message `one_of must be a non-empty string.` No command runs.
- When a group has no provided option, parsing raises `click.UsageError`. Its message begins with `Missing option: one of `, lists the group’s option spellings separated by comma and space, and ends with ` is required.` For a group containing `--user` followed by `--token`, the exact message is `Missing option: one of --user, --token is required.` The user sees `Error: Missing option: one of --user, --token is required.` on the `Error:` line.

## Examples

```python
import click
from click.testing import CliRunner

@click.command(name="cli")
@click.option("--user", one_of="identity")
@click.option("--token", one_of="identity")
def cli(user, token):
    click.echo(user or token)

result = CliRunner().invoke(cli, [])
assert result.exit_code == 2
assert result.output == (
    "Usage: cli [OPTIONS]\n"
    "Try 'cli --help' for help.\n"
    "\n"
    "Error: Missing option: one of --user, --token is required.\n"
)
```

```python
import click
from click.testing import CliRunner

@click.command(name="cli")
@click.option("--user", one_of="identity")
@click.option("--token", one_of="identity")
def cli(user, token):
    click.echo(user or token)

result = CliRunner().invoke(cli, ["--token", "abc"])
assert result.exit_code == 0
assert result.output == "abc\n"
```

## Constraints

- Options without `one_of` must never be checked for this requirement.
- Do not change parameter parsing order, help output, or existing error messages when this feature is not used.
- Keep the existing behavior of option defaults, environment variables, prompts, and parameter sources unchanged.
- Add no dependencies; use only the standard library.
