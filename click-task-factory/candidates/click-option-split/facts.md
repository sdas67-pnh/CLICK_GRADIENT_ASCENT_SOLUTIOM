## Current API

- `Option.__init__(param_decls=None, show_default=None, prompt=False, confirmation_prompt=False, prompt_required=True, hide_input=False, is_flag=None, flag_value=UNSET, multiple=False, count=False, allow_from_autoenv=True, type=None, help=None, hidden=False, show_choices=True, show_envvar=False, deprecated=False, **attrs) -> None`. There is no named `split` parameter.
- `option(*param_decls: str, cls: type[Option] | None = None, **attrs: t.Any) -> t.Callable[[FC], FC]`. It forwards keyword arguments unchanged to the option-class constructor, except for `cls`.

## How errors look today

- For a `BadParameter` with an option whose `opts` contains `--tag`, the `Error:` line is `Error: Invalid value for '--tag': {message}`. The actual message text depends on the error and is not shown.
- Multiple option names are joined with ` / ` and quoted individually. If `show_envvar=True` and an envvar is set, the hint appends `(env var: 'NAME')` (or comma-separated quoted names for multiple envvars).
- There is no current `split`-specific error text or splitting behavior shown.

## Existing behaviour that must stay

- `multiple` defaults to `False`; `type` defaults to `None`. `count` sets the default to `0` when the default is `UNSET`.
- `flag_value` and the default can retain `UNSET`; automatic values are resolved lazily as described in the source.
- Environment-variable hints are included only when `show_envvar` is true and `envvar` is set. Help rendering and multiple-value conversion details are not shown.

## Corrections to the idea

- `split` is not a named parameter in the current `Option` signature. Although `@click.option` forwards extra keywords, the excerpts do not show `Option` accepting `split` or define its splitting, validation, or error behavior.
