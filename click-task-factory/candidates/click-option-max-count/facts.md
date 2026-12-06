## Current API
- `Option.__init__(param_decls=None, show_default=None, prompt=False, confirmation_prompt=False, prompt_required=True, hide_input=False, is_flag=None, flag_value=UNSET, multiple=False, count=False, allow_from_autoenv=True, type=None, help=None, hidden=False, show_choices=True, show_envvar=False, deprecated=False, **attrs)`. There is no `max_count` parameter.
- `option(*param_decls, cls=None, **attrs)` forwards keyword attributes to the option class constructor.

## How errors look today
- The excerpts show no existing maximum-count validation or error for a count option.
- `BadParameter` formats a parameter error as `Invalid value for {param_hint}: {message}`. For `-v` and `--verbose`, the hint is `'-v' / '--verbose'`. Thus, if the proposed `BadParameter` were raised, its `Error:` line would be: `Error: Invalid value for '-v' / '--verbose': count 4 exceeds maximum 3`.
- When `show_envvar=True` and an envvar is set, `Option.get_error_hint` appends an env-var hint; the exact resulting error depends on the configured envvar.

## Existing behaviour that must stay
- `count` defaults to `False`; when it is true and `default` is `UNSET`, `Option.__init__` sets `default` to `0`.
- `count` is stored on the option. How occurrences are parsed or accumulated is not shown.
- Option error hints use declared option names joined with ` / `. Envvar names are quoted and joined with `, ` when shown.
- Help-output behavior and whether parsing changes affect help output are not shown.

## Corrections to the idea
- `max_count` is not currently an `Option.__init__` parameter, and no current max-count behavior or construction-time validation is shown.
- That a count option’s value is the occurrence count is not shown in these excerpts.
- The proposed exception type, validation rules, and claim that an unprovided option “never fails” are not current behavior shown by the source.
