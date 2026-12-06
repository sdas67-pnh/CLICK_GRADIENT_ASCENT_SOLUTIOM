## Current API
- `Group.__init__(self, name: str | None = None, commands: cabc.MutableMapping[str, Command] | cabc.Sequence[Command] | None = None, invoke_without_command: bool = False, no_args_is_help: bool | None = None, subcommand_metavar: str | None = None, chain: bool = False, result_callback: t.Callable[..., t.Any] | None = None, **kwargs: t.Any) -> None`
- `Group.get_command(self, ctx: Context, cmd_name: str) -> Command | None`
- `case_sensitive` is not in the shown `Group.__init__` signature.

## How errors look today
- The idea names no parameters or options, so parameter- or option-specific `Invalid value for ...` text is not applicable.
- `get_command` looks up `self.commands.get(cmd_name)`. An absent name returns `None`.
- `NoSuchCommand` with no custom message formats its message as `No such command 'foo'.` for the concrete name `foo`. With no possibilities, the `Error:` line is `Error: No such command 'foo'.`
- Ambiguous-command error text is not shown.

## Existing behaviour that must stay
- `commands` defaults to `None`, which initializes an empty mapping. A sequence is converted to a mapping using each named command.
- `invoke_without_command` defaults to `False`; `no_args_is_help` defaults to its inverse. The shown `get_command` uses exact dictionary-key lookup.
- `NoSuchCommand` may append formatted possibilities when they are present; the exact resulting text depends on those possibilities.
- `UsageError.show` can print a help hint when a help option exists. The hint uses the longest help-option name. Counting behavior is not shown.
- `Option.get_error_hint` appends shown environment-variable names when `show_envvar` and `envvar` are set; option hint formatting is not otherwise part of this feature.

## Corrections to the idea
- The proposed `case_sensitive=True` parameter and case-insensitive or ambiguity handling are not present in the shown source. The current lookup is an exact mapping lookup.
- The excerpt shows that a missing lookup returns `None` and shows `NoSuchCommand`’s default message, but does not show the dispatch path that raises it.
