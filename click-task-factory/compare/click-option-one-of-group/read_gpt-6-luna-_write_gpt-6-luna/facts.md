## Current API
- `Option.__init__(self, param_decls=None, show_default=None, prompt=False, confirmation_prompt=False, prompt_required=True, hide_input=False, is_flag=None, flag_value=UNSET, multiple=False, count=False, allow_from_autoenv=True, type=None, help=None, hidden=False, show_choices=True, show_envvar=False, deprecated=False, **attrs) -> None`. No `one_of` parameter is shown.
- `option(*param_decls: str, cls: type[Option] | None = None, **attrs: t.Any) -> t.Callable[[FC], FC]`; keyword attributes are forwarded to the option constructor.
- `Command.parse_args(self, ctx: Context, args: list[str]) -> list[str]`. It parses arguments, handles parameter results, converts `UNSET` values in `ctx.params` to `None`, then sets `ctx.args`.
- `ParameterSource` is shown as an `enum.IntEnum`; its members and values are not shown.

## How errors look today
- No current missing-`one_of`-group error or required-option error text is shown.
- For a `BadParameter` associated with `--user`, `Option.get_error_hint` supplies `'--user'`; with message `bad value`, the `Error:` line is `Error: Invalid value for '--user': bad value`. For `--token` and the same message, it is `Error: Invalid value for '--token': bad value`.
- How a missing group would be routed through `ctx.fail`, and its printed text, are not shown.

## Existing behaviour that must stay
- `Option.count` defaults to `False`; when `count=True` and no default is set, the option default becomes `0`.
- `Option.allow_from_autoenv` defaults to `True`; `show_envvar` defaults to `False`. An environment-variable hint is appended to an option’s error hint only when `show_envvar` is true and `envvar` is set.
- `parse_args` handles parsed parameters before converting `UNSET` values in `ctx.params` to `None`.
- Help-output behavior and `ParameterSource` values are not shown.

## Corrections to the idea
- The excerpts do not show the `ParameterSource` members `DEFAULT` or `DEFAULT_MAP`, or how parameter sources behave for defaults. Those claims cannot be confirmed from this source.
- The proposed exact missing-group message and the construction-time behavior for invalid `one_of` values are not current behavior shown in these excerpts.
