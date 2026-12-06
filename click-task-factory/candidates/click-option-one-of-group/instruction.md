# Option one_of Group Requirement

## Summary
Add an optional `one_of` group name to options so a command can require that at least one option in each named group is supplied. This supports alternatives such as requiring a user name or an access token without requiring both. Options without a group name retain their current behavior.

## API
```python
from click import Option, option

class Option:
    def __init__(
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
    ): ...

def option(*param_decls, cls=None, **attrs): ...
```

`one_of` is an optional, case-sensitive group name. Options with the same non-`None` name belong to the same required group. The `option` decorator accepts it as a keyword attribute and passes it to the option class.

## Behaviour
1. If `one_of` is `None`, the option does not belong to a group and is not checked.
2. A non-`None` `one_of` value must be a non-empty string. The empty string is invalid. Whitespace is not stripped, so a string containing only whitespace is a valid group name.
3. Group names are compared exactly, including case. Options with equal names form one group, regardless of whether their declarations are adjacent.
4. After ordinary command-line parsing and existing extra-argument checks succeed, each group on the command is checked before parsing returns. Groups are checked in the order their first member appears in the command’s parameter declaration order.
5. A group is satisfied if at least one member’s `ParameterSource` is neither `DEFAULT` nor `DEFAULT_MAP`. A value explicitly supplied on the command line, obtained from an environment variable, or obtained from a prompt counts as provided.
6. An option’s default value does not satisfy its group, whether the default was declared on the option or supplied through a default map. A default value equal to a command-line or environment value still counts as provided when that value came from that source.
7. An explicitly supplied empty string counts as provided if ordinary type conversion accepts it. Repeated or multiple occurrences of a grouped option count as provided if ordinary parsing accepts them.
8. Every grouped option is checked, including hidden options, options with `expose_value=False`, and groups containing only one option.
9. For an unsatisfied group, the error lists one spelling per member: the first declared option spelling for that option. Spellings are listed in command parameter declaration order and separated by comma and space. The message is `Missing option: one of ` followed by those spellings and ` is required.` For example, a group containing `--user` followed by `--token` produces `Missing option: one of --user, --token is required.`
10. A group check runs only if ordinary parsing completes. Existing parsing errors take precedence. Help or another eager option that exits during parsing is not blocked by a group requirement.
11. Groups apply only to options declared on the command being parsed. They do not combine options on a parent command with options on a subcommand.
12. Adding `one_of` does not alter help output.

## Errors
- When `one_of` is neither `None` nor a string, or is the empty string, constructing the option raises `TypeError` with the exact message `one_of must be a non-empty string or None`.
- When parsing succeeds but a group has no provided member, parsing raises `click.UsageError`. Its message follows the format described in Behaviour. For a group declared with `--user` followed by `--token`, the exact message is `Missing option: one of --user, --token is required.` The user sees the line `Error: Missing option: one of --user, --token is required.`

## Examples
```python
import click
from click.testing import CliRunner


@click.command()
@click.option("--user", one_of="identity")
@click.option("--token", one_of="identity")
def cli(user, token):
    click.echo(user or token)


runner = CliRunner()

result = runner.invoke(cli, ["--user", "alice"])
assert result.exit_code == 0
assert result.output == "alice\n"
```

```python
import click
from click.testing import CliRunner


@click.command()
@click.option("--user", one_of="identity")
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
- Code that does not use `one_of` must retain its current behavior, parsing order, help output, and error messages.
- The feature must not change existing help output, including help output for commands that use `one_of`.
- Use no new dependencies; only the Python standard library.
