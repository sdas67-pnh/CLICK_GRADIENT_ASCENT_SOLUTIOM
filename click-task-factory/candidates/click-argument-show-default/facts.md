## Current API
- `Argument.__init__(self, param_decls: cabc.Sequence[str], required: bool | None = None, help: str | None = None, **attrs: t.Any) -> None`. `show_default` is not an explicit parameter.
- `Argument.get_help_record(self, ctx: Context) -> tuple[str, str]` returns `(self.make_metavar(ctx), self.help or "")`.
- `Parameter.__init__` has `default: t.Any | t.Callable[[], t.Any] | None = UNSET`; the shown `Parameter.get_default` overload is `get_default(self, ctx: Context, call: t.Literal[True] = True) -> t.Any | None`.

## How errors look today
- For the documented example’s optional `name` argument, `Argument.get_error_hint` returns the exact hint `'[NAME]'`; for required `count`, it returns `'COUNT'`.
- `BadParameter.format_message` formats an argument error as `Invalid value for {quoted hint}: {message}`. The complete `Error:` line depends on the supplied message, which is not shown.
- `UsageError.show` prints `Error: {message}`. No specific invalid-argument message is shown.

## Existing behaviour that must stay
- An argument with no explicit default and `nargs > 0` is required by default. An argument with an explicit default is not required by default.
- An argument help record always contains its metavar and `help or ""`. The positional-arguments section appears only if at least one argument has `help is not None`; when it appears, it lists every argument.
- The provided help output for the documented example includes `[NAME]  Name to greet.` and `COUNT` with an empty description. The plain example, whose only argument has no help, has no positional-arguments section.
- Option help records append `default: ...` when `"default"` is present in `get_help_extra(ctx)`. Environment-variable and other extra-item formatting is shown in `Option.get_help_record`; how those extras are produced is not shown.

## Corrections to the idea
- The current `Argument` API has no `show_default` parameter, and its help record does not inspect or append the default.
- Callable-default rendering through `get_default(ctx)` is not shown in these excerpts.
