## Current API
- `Option.__init__(param_decls=None, show_default=None, prompt=False, confirmation_prompt=False, prompt_required=True, hide_input=False, is_flag=None, flag_value=UNSET, multiple=False, count=False, allow_from_autoenv=True, type=None, help=None, hidden=False, show_choices=True, show_envvar=False, deprecated=False, **attrs)`; there is no named `max_count` parameter.
- `option(*param_decls, cls=None, **attrs)` forwards keyword attributes to the option class constructor.

## How errors look today
- No `max_count` validation error is shown in the source. Passing `max_count` through `Option`’s `**attrs` forwards it to `Parameter.__init__`, whose signature does not accept it.
- For an option declared `-v` and `--verbose`, `Option.get_error_hint` returns `'-v' / '--verbose'`. `BadParameter.format_message` wraps the hint and message as `Invalid value for {param_hint}: {message}`; `_join_param_hints`’s implementation is not shown.
- If a `BadParameter` with message `count 4 exceeds maximum 3` were raised for that option, the feature idea’s `Error: Invalid value for '-v' / '--verbose': count 4 exceeds maximum 3` follows the shown formatting pattern. That error is not produced by any max-count behavior shown here.

## Existing behaviour that must stay
- When `count=True` and `default` is `UNSET`, `Option.__init__` sets `self.default` to `0`.
- `count` and `flag_value` are stored as provided; `flag_value` remains `UNSET` when not passed.
- Option error hints include environment-variable names only when `show_envvar` and `envvar` are set.
- Help-output and parsing behavior are not shown in these excerpts.

## Corrections to the idea
- `max_count` is not currently a named `Option.__init__` parameter; the source shows no max-count validation or runtime behavior.
- The excerpts show the zero default for an unprovided count option, but do not show that its parsed value is an occurrence count or that it cannot fail.
