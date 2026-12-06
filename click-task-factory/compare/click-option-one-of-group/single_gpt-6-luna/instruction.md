# Option one-of group requirement

## Summary
Allow related options to be declared as members of a named group that requires at least one member to be provided. This is useful when a command accepts alternative ways to supply the same information, such as a username or an access token.

## API
```python
from click import Option, option

Option(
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
)

option(*param_decls, cls=None, **attrs)
```

`one_of` is an optional, non-empty string naming the group the option belongs to. Pass it directly to `Option` or as a keyword argument to `option`, such as `@option("--user", one_of="identity")`. The `option` signature is unchanged; it accepts `one_of` through `**attrs`.

## Behaviour
1. Options whose `one_of` values are equal strings belong to the same group. Group names are compared exactly and case-sensitively.
2. Each group includes only options declared on the command being parsed. Options on a parent command do not join a child command’s group.
3. After a command finishes parsing normally, each group must have at least one member whose parameter source is neither `DEFAULT` nor `DEFAULT_MAP`. A value supplied on the command line, from an environment variable, or by a prompt counts as provided, including an empty value if that value is accepted by the option’s type.
4. A value supplied by an option’s declared default or by the context’s default map does not count as provided. The option’s value itself does not affect this decision; only its parameter source does.
5. Every option in a group must be provided when the group has only one member.
6. If multiple groups are missing, report only the first missing group in the order its first member appears in the command’s parameter declarations.
7. In the error message, list group members in command parameter declaration order, separated by comma and space. Represent each option by its declared option strings: a single string is shown without quotes; when an option has multiple strings, show each in single quotes, joined by ` / `. For example, an option declared as `"-u", "--user"` is represented as `'-u' / '--user'`.
8. A group is checked independently on every command invocation. Reusing a group name on another command does not combine the groups.
9. A help request that exits during parsing continues to display help normally and does not fail because a group is missing.
10. Options without `one_of` are not checked by this feature.

## Errors
- When `one_of` is an empty string or is not a string, constructing the option raises `TypeError` with the exact message `one_of must be a non-empty string.` This applies whether the option is constructed directly or through `click.option`.
- When parsing completes normally and a group has no provided member, `ctx.fail` raises `UsageError` with the exact message `Missing option: one of --user, --token is required.` for a group containing `--user` and `--token` in that order. The user sees `Error: Missing option: one of --user, --token is required.`

## Examples
```python
import click
from click.testing import CliRunner


@click.command()
@click.option("--user", one_of="identity")
@click.option("--token", one_of="identity")
def cli(user, token):
    pass


runner = CliRunner()

result = runner.invoke(cli, [])
assert result.exit_code == 2
assert result.output == (
    "Usage: cli [OPTIONS]\n"
    "Try 'cli --help' for help.\n"
    "\n"
    "Error: Missing option: one of --user, --token is required.\n"
)

result = runner.invoke(cli, ["--token", "abc"])
assert result.exit_code == 0
assert result.output == ""
```

```python
import click
from click.testing import CliRunner


@click.command()
@click.option("--user", default="alice", one_of="identity")
@click.option("--token", one_of="identity")
def cli(user, token):
    pass


result = CliRunner().invoke(cli, [])
assert result.exit_code == 2
assert result.output == (
    "Usage: cli [OPTIONS]\n"
    "Try 'cli --help' for help.\n"
    "\n"
    "Error: Missing option: one of --user, --token is required.\n"
)
```

## Constraints
- Code that does not use `one_of` must behave exactly as it does today.
- Parsing order, help output, and existing error messages must remain unchanged when the feature is not used.
- Do not add dependencies; use only the Python standard library.
