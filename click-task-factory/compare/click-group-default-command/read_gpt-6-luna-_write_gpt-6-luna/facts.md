## Current API
- `Group.__init__(self, name: str | None = None, commands: cabc.MutableMapping[str, Command] | cabc.Sequence[Command] | None = None, invoke_without_command: bool = False, no_args_is_help: bool | None = None, subcommand_metavar: str | None = None, chain: bool = False, result_callback: t.Callable[..., t.Any] | None = None, **kwargs: t.Any) -> None`. No `default_command` parameter is shown.
- `Group.group` is shown with overload `def group(self, __func: t.Callable[..., t.Any]) -> Group`; its full signature is not shown.
- `click.group` is shown with overload `def group(name: _AnyCallable) -> Group`; its full signature and forwarding behavior are not shown.

## How errors look today
- For an unknown command named `run`, with no close-match possibilities, the `Error:` line is `Error: No such command 'run'.` Possibility suggestions may be appended when present.
- No parameter or option for `default_command` exists in the shown API. Its parameter-error text is not shown.

## Existing behaviour that must stay
- If `no_args_is_help` is `None`, `Group.__init__` sets it to `not invoke_without_command`.
- `invoke_without_command` defaults to `False`; `commands` defaults to an empty mapping.
- The group’s default subcommand dispatch behavior, help rendering, and argument counting are not shown.
- `UsageError.show` may print a usage line and help hint before the `Error:` line when a context is available and the command has a help option.

## Corrections to the idea
- `default_command` is not present in the shown `Group.__init__` signature. Whether `click.group` forwards it, or how default-command dispatch and missing-default errors behave, is not shown.
- The proposed no-argument precedence and `default_command=None` behavior are not shown by this source.
