## Current API
- `Option.__init__(param_decls: cabc.Sequence[str] | None = None, show_default: bool | str | None = None, prompt: bool | str = False, confirmation_prompt: bool | str = False, prompt_required: bool = True, hide_input: bool = False, is_flag: bool | None = None, flag_value: t.Any = UNSET, multiple: bool = False, count: bool = False, allow_from_autoenv: bool = True, type: types.ParamType[t.Any] | t.Any | None = None, help: str | None = None, hidden: bool = False, show_choices: bool = True, show_envvar: bool = False, deprecated: bool | str = False, **attrs: t.Any) -> None`. There is no named `split` parameter.
- `option(*param_decls: str, cls: type[Option] | None = None, **attrs: t.Any) -> t.Callable[[FC], FC]`. It forwards keyword attributes unchanged to the option class, except `cls`.
- `Parameter.get_error_hint(self, ctx: Context | None) -> str`; `Option.get_error_hint(self, ctx: Context | None) -> str`.

## How errors look today
- `BadParameter` uses `Invalid value for {param_hint}: {message}` when it has a parameter or explicit hint. For an option whose names are exactly `['--tag']`, a bad value `"bad value"` produces `Error: Invalid value for '--tag': bad value`.
- Multiple option names are joined as quoted names separated by ` / `; for `['--tag', '-t']`, the hint is `'--tag' / '-t'`.
- With `show_envvar=True` and an environment variable, the option hint appends ` (env var: 'NAME')` (each configured name is quoted). No current split-specific error line is shown.

## Existing behaviour that must stay
- `multiple` defaults to `False`; `count` defaults to `False`. When `count=True` and the default is `UNSET`, the option default becomes `0`.
- The option stores `type`, `multiple`, `show_default`, `show_choices`, `show_envvar`, and `allow_from_autoenv`; the excerpts do not show how multiple values are parsed or converted.
- Environment-variable names are included in error hints only when `show_envvar` is true and `envvar` is set.
- The decorator forwards attributes to the option constructor. Help-related attributes are accepted and stored as shown; rendered help output is not shown.

## Corrections to the idea
- `split` is not a current named `Option` argument or a behavior shown in these excerpts. The proposed splitting behavior, empty-piece behavior, and stated construction errors are not current behavior shown here.
