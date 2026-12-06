## Current API
- `click.JSON` and its exports are **not shown**. The visible type declaration is `class ParamType(t.Generic[_ValueT_co, _InputT_contra], abc.ABC)`.
- Relevant visible signatures:
  - `Parameter.get_error_hint(self, ctx: Context | None) -> str`
  - `Option.get_error_hint(self, ctx: Context | None) -> str`
  - `BadParameter.__init__(self, message: str, ctx: Context | None = None, param: Parameter | None = None, param_hint: cabc.Sequence[str] | str | None = None) -> None`
  - `BadParameter.format_message(self) -> str`

## How errors look today
- With neither `param_hint` nor `param`, the `Error:` line is `Error: Invalid value: {message}`.
- With a `param_hint` or a parameter, it is `Error: Invalid value for {param_hint}: {message}`. Parameter option names are joined with ` / ` and individually quoted; an option’s environment-variable text may be appended when `show_envvar` and `envvar` are set.
- Concrete parameter names and messages are not shown, so concrete rendered values are not shown.

## Existing behaviour that must stay
- `BadParameter` defaults `ctx`, `param`, and `param_hint` to `None`.
- An option’s environment-variable names are individually quoted and joined with `, ` in its error hint when the shown conditions apply.
- `UsageError.show` prints usage and a help hint before the error when a context and help option are available. The hint uses the longest help-option name.
- Counting behavior is not shown.

## Corrections to the idea
- The existence, exports, constructor, and conversion behavior of `click.JSON` are not shown.
- The stated JSON edge cases and accepted values are not shown.
- If `BadParameter("Invalid JSON value: ...")` is raised without a parameter or hint, the displayed line is prefixed by `Error: Invalid value: `; the constructor message itself is not the entire displayed line.
