## Current API
- `Parameter.get_error_hint(self, ctx: Context | None) -> str`.
- `Option.get_error_hint(self, ctx: Context | None) -> str`.
- `BadParameter.__init__(self, message: str, ctx: Context | None = None, param: Parameter | None = None, param_hint: cabc.Sequence[str] | str | None = None) -> None`.
- `BadParameter.format_message(self) -> str`.
- The `ParamType` class declaration is shown, but its constructor signature is not shown. A `JSON` class or its exports are not shown.

## How errors look today
- With `BadParameter("bad", param_hint="--value")`, the `Error:` line is `Error: Invalid value for --value: bad`.
- With `BadParameter("bad")` and no parameter hint or parameter, the line is `Error: Invalid value: bad`.
- For an option, its error hint joins option names with ` / ` and surrounds each with single quotes. If `show_envvar` is true and an envvar is set, its hint adds ` (env var: 'NAME')` (or quotes and joins multiple names with `, `).
- The JSON-specific error text is not shown.

## Existing behaviour that must stay
- `BadParameter` defaults `ctx`, `param`, and `param_hint` to `None`.
- `Option.get_error_hint` adds environment-variable text only when `show_envvar` and `envvar` are truthy.
- `UsageError.show` prints usage and, when available, a help suggestion before the `Error:` line. It chooses the longest help-option name for that suggestion.
- Counting behavior is not shown.

## Corrections to the idea
- The excerpts do not show a current `click.JSON` class, its exports, JSON conversion behavior, or JSON-specific errors; these claims cannot be verified from the provided source.
