## Current API
- `Option.__init__(param_decls=None, show_default=None, prompt=False, confirmation_prompt=False, prompt_required=True, hide_input=False, is_flag=None, flag_value=UNSET, multiple=False, count=False, allow_from_autoenv=True, type=None, help=None, hidden=False, show_choices=True, show_envvar=False, deprecated=False, **attrs)`.
- `option(*param_decls, cls=None, **attrs)` forwards declarations and attributes to the option class; `one_of` is not an explicit parameter in its signature.
- `Command.parse_args(self, ctx, args) -> list[str]` parses parameters, converts `UNSET` values in `ctx.params` to `None`, checks extra arguments, then sets `ctx.args`. No group check appears in this method.
- `ParameterSource` is an `enum.IntEnum`; its members and values are not shown.

## How errors look today
- No one-of-group error is produced by the shown source.
- `UsageError.show` prints an error line in the form `Error: {message}`. The concrete message depends on the supplied message.
- `BadParameter.format_message` uses `Invalid value for {param_hint}: {message}` when a parameter hint is available, or `Invalid value: {message}` when it is not. `Option.get_error_hint` joins option declarations with ` / `; with `show_envvar=True` and an envvar, it appends `(env var: '...')`. Full concrete output depends on declarations, message, and envvar, which are not specified here.
- The proposed `Missing option: one of --user, --token is required.` line is not present in the shown source.

## Existing behaviour that must stay
- `Option` defaults include `multiple=False`, `count=False`, and `allow_from_autoenv=True`. A count option with no explicit default gets default `0`.
- `Parameter.default` defaults to `UNSET`; `Command.parse_args` converts remaining `UNSET` parameter values to `None`.
- Option error hints may include envvar names when `show_envvar` is true. Help output details are not shown.

## Corrections to the idea
- `Option.__init__` currently has no `one_of` parameter, and the shown `Command.parse_args` has no one-of validation.
- The source does not show validation for an empty or non-string `one_of`, group handling based on `ParameterSource`, or a group error message. These are proposed behavior, not existing behavior.
