## Current API
- `Group.__init__(self, name: str | None = None, commands: cabc.MutableMapping[str, Command] | cabc.Sequence[Command] | None = None, invoke_without_command: bool = False, no_args_is_help: bool | None = None, subcommand_metavar: str | None = None, chain: bool = False, result_callback: t.Callable[..., t.Any] | None = None, **kwargs: t.Any) -> None`. It has no `default_command` parameter.
- The shown `Group.group` overload is `group(self, __func: t.Callable[..., t.Any]) -> Group`. The decorator’s implementation and full signature are not shown; the shown `click.decorators.group` overload is `group(name: _AnyCallable) -> Group`.

## How errors look today
- The feature idea names no CLI parameter or option with a validation error; such error text is not shown.
- For a missing command named `run`, `NoSuchCommand`’s default message is `No such command 'run'.` Its `Error:` line is `Error: No such command 'run'.` If possibilities are supplied and matched, the message also includes formatted suggestions; their exact text is not shown.

## Existing behaviour that must stay
- `no_args_is_help` defaults to `not invoke_without_command`; `invoke_without_command` defaults to `False`.
- The default subcommand metavar depends on `chain` and `invoke_without_command`; its exact defaults are set in `Group.__init__`.
- Option error hints append `(env var: 'NAME')` when `show_envvar` and `envvar` are set; multiple environment-variable names are comma-separated.
- Exact rendered help output and counting behaviour are not shown.

## Corrections to the idea
- The current `Group.__init__` signature has no `default_command`; the decorator’s forwarding behavior is not shown.
- Dispatch behavior for a default command, including the stated precedence and missing-default case, is not shown.
