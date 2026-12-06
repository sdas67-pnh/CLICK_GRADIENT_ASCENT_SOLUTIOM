## Current API
- `Group.__init__(self, name: str | None = None, commands: cabc.MutableMapping[str, Command] | cabc.Sequence[Command] | None = None, invoke_without_command: bool = False, no_args_is_help: bool | None = None, subcommand_metavar: str | None = None, chain: bool = False, result_callback: t.Callable[..., t.Any] | None = None, **kwargs: t.Any) -> None`
- `Group.get_command(self, ctx: Context, cmd_name: str) -> Command | None`
- `NoSuchCommand.__init__(self, command_name: str, message: str | None = None, possibilities: cabc.Iterable[str] | None = None, ctx: Context | None = None) -> None`
- `case_sensitive` is not in the shown `Group.__init__` signature. No parameter or option error text for it is shown.

## How errors look today
- An unknown name passed to `NoSuchCommand("foo")`, without possibilities, formats as `No such command 'foo'.`; `UsageError.show` prints the error line `Error: No such command 'foo'.`
- If possibilities are supplied and close matches are found, `NoSuchCommand.format_message` appends formatted possibilities; the exact appended text is not shown.
- The error line for an ambiguous command is not shown in the source.

## Existing behaviour that must stay
- If `commands` is `None`, `Group` initializes it to `{}`. A sequence is converted to a mapping by each command’s non-`None` name.
- `get_command` currently returns `self.commands.get(cmd_name)`: it performs the mapping’s exact-key lookup and returns `None` when no key is found.
- `no_args_is_help` defaults to the inverse of `invoke_without_command`. The default subcommand metavar depends on `chain` and `invoke_without_command`.
- `UsageError.show` prints usage and, when a help option exists, a help hint before the `Error:` line. Option error hints include environment-variable names when `show_envvar` and `envvar` are set. Counting behavior is not shown.

## Corrections to the idea
- `case_sensitive=True` is not a current `Group` parameter in the shown signature.
- The source shows exact-key lookup and a `None` result for a missing mapping key. How that result leads to `NoSuchCommand` is not shown.
- Raising `UsageError` for ambiguous matches is not existing behavior shown in these excerpts.
