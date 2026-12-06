## Current API
- `Argument.__init__(self, param_decls: cabc.Sequence[str], required: bool | None = None, help: str | None = None, **attrs: t.Any) -> None`. It has no explicit `show_default` parameter.
- `Parameter.__init__` accepts `param_decls=None, type=None, required=False, default=UNSET, callback=None, nargs=None, multiple=False, metavar=None, expose_value=True, is_eager=False, envvar=None, shell_complete=None, deprecated=False, help=None`, in that order. It has no `show_default` parameter.
- The visible `Parameter.get_default` overload is `get_default(self, ctx: Context, call: t.Literal[True] = True) -> t.Any | None`. Its implementation is not shown.

## How errors look today
- The feature idea describes help output, not an error-producing operation. No concrete `Error:` line for its help-record cases is shown.
- `BadParameter` uses `Invalid value for {param_hint}: {message}` when there is a parameter or hint, and `Invalid value: {message}` otherwise. The `Error:` prefix is added by `UsageError.show`. Concrete parameter names and messages are not provided.
- Argument hints depend on context: with a context they use `make_metavar(ctx)`; without one they use `human_readable_name`. Option names are quoted and joined with ` / `; an option with `show_envvar` and an environment variable adds ` (env var: '...')` (or a quoted, comma-separated list). Concrete names are not provided.

## Existing behaviour that must stay
- `Parameter.default` defaults to `UNSET`; `_default_explicit` records whether the constructor received a value other than `UNSET`.
- An argument with no explicit default is automatically required when its `nargs` is greater than zero; an argument with an explicit default is automatically not required. Explicit `required` overrides this.
- `Argument` rejects `multiple` in `attrs`. Parameter and argument help-record formatting, including callable-default rendering, is not shown.
- Option environment-variable error hints are conditional on `show_envvar` and `envvar`. Help output behavior is not shown.

## Corrections to the idea
- `show_default` is not in either visible constructor signature. As written, `Argument(..., show_default=...)` is passed through `attrs` to `Parameter`, whose shown signature does not accept it.
- Calling callable defaults through `get_default(ctx)` and the proposed help-record formats are not shown, so they cannot be confirmed from these excerpts.
