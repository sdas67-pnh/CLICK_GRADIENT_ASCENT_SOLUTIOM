## Current API
- `Option.__init__(self, param_decls=None, show_default=None, prompt=False, confirmation_prompt=False, prompt_required=True, hide_input=False, is_flag=None, flag_value=UNSET, multiple=False, count=False, allow_from_autoenv=True, type=None, help=None, hidden=False, show_choices=True, show_envvar=False, deprecated=False, **attrs)`. There is no `disjoint_with` parameter in the shown signature.
- `option(*param_decls, cls=None, **attrs)` forwards keyword attributes unchanged to the option class constructor.
- `Command.parse_args(self, ctx, args)` parses arguments, handles parameter results, converts `UNSET` values in `ctx.params` to `None`, then checks extra arguments and returns the remaining arguments.

## How errors look today
- `UsageError.show` prints the error line as `Error: {message}`, where the message is `format_message()`.
- For a `BadParameter` with `param` set to an option whose only option name is `--exclude`, the hint is `'--exclude'`, and the line is `Error: Invalid value for '--exclude': {message}`. Multiple option names are joined with ` / ` and each is quoted. If `show_envvar=True` and an envvar is set, the hint also includes ` (env var: 'NAME')` (or comma-separated quoted names).
- No overlap validation or overlap-specific error message is shown in the source.

## Existing behaviour that must stay
- `multiple` defaults to `False`; `count` defaults to `False`. When `count=True` and the default is `UNSET`, the option default becomes `0`.
- Option environment-variable display is controlled by `show_envvar`; its default is `False`.
- Parsing converts `UNSET` values in `ctx.params` to `None`. The shown excerpts do not establish help-generation behavior or value-conversion details.

## Corrections to the idea
- `disjoint_with` is not in the shown `Option.__init__` signature; the shown `option` decorator forwards attributes but does not itself define or validate them.
- The source does not show referenced-option checks, overlap checks, or their construction/parsing-time exceptions. The proposed overlap messages are not existing behavior. If passed as a `BadParameter` message for `--exclude`, the displayed lines would be `Error: Invalid value for '--exclude': value 'a' also appears in '--exclude'` and `Error: Invalid value for '--exclude': values 'a', 'b' also appear in '--exclude'`.
