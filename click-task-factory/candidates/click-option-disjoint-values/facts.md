## Current API
- `Option.__init__(self, param_decls=None, show_default=None, prompt=False, confirmation_prompt=False, prompt_required=True, hide_input=False, is_flag=None, flag_value=UNSET, multiple=False, count=False, allow_from_autoenv=True, type=None, help=None, hidden=False, show_choices=True, show_envvar=False, deprecated=False, **attrs)`. There is no `disjoint_with` parameter in the current signature.
- `option(*param_decls, cls=None, **attrs)` forwards keyword attributes to the option class constructor.
- `Command.parse_args(self, ctx: Context, args: list[str]) -> list[str]` parses arguments, then handles parameter results before checking for extra arguments.

## How errors look today
- The source shows no overlap check or error for overlapping values. It therefore does not show an `Error:` line for this case.
- `BadParameter` with a parameter formats as `Invalid value for {param_hint}: {message}`. For an option declared only as `--exclude`, a `BadParameter` with message `bad` produces the error line `Error: Invalid value for '--exclude': bad`.
- Option hints use the option’s declared names joined by ` / `, each in single quotes. If `show_envvar=True` and an envvar is set, the hint appends ` (env var: 'NAME')` for a single envvar.

## Existing behaviour that must stay
- `multiple` defaults to `False`; `count` defaults to `False`. A count option with no explicit default gets default `0`.
- `allow_from_autoenv` defaults to `True`. Environment variables are included in an option’s error hint only when `show_envvar` is true and an envvar is set.
- `Command.parse_args` handles parsed parameter results before converting `UNSET` values in `ctx.params` to `None`. Option help-related defaults include `hidden=False` and `show_choices=True`.

## Corrections to the idea
- `disjoint_with` and the proposed overlap-validation behavior are not in the current source. The stated constructor and parsing errors, overlap messages, and comparison rules are not shown.
