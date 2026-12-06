## Current API
- `Command.__init__(name, context_settings=None, callback=None, params=None, help=None, epilog=None, short_help=None, options_metavar="[OPTIONS]", add_help_option=True, no_args_is_help=False, hidden=False, deprecated=False) -> None`
- `Group.__init__(name=None, commands=None, invoke_without_command=False, no_args_is_help=None, subcommand_metavar=None, chain=False, result_callback=None, **kwargs) -> None`
- Neither shown signature has a `sort_options` parameter.
- `Command.format_options(self, ctx: Context, formatter: HelpFormatter) -> None`; `Group.format_options(self, ctx: Context, formatter: HelpFormatter) -> None`.

## How errors look today
- The feature idea introduces no parameter-validation error. Error-line text for `sort_options` is not shown.
- For an option with names `-a` and `--alpha`, `BadParameter` would format its hint as `Invalid value for '-a' / '--alpha': {message}`. With shown environment-variable display enabled and `MY_VAR`, the hint becomes `'-a' / '--alpha' (env var: 'MY_VAR')`. Concrete error output for the feature’s proposed flag is not shown.

## Existing behaviour that must stay
- `Command.params` defaults to `[]`; its documented order is the order shown in help and used for execution. Eager parameters are handled before non-eager ones.
- `Command.format_options` iterates `get_params(ctx)`, includes help records only when non-`None` and the parameter is not an `Argument`, and writes them in that iteration order. It writes an “Options” section only if records exist.
- `Group.format_options` calls the command implementation first, then formats commands.
- `add_help_option` defaults to `True`. Whether the automatic help option appears in `get_params` is not shown.
- Environment-variable names in option error hints are individually quoted and comma-joined.

## Corrections to the idea
- `sort_options` is not part of the shown current `Command` API; `Group` passes `**kwargs` to `Command`, but the current constructor has no such parameter.
- Current formatting does not sort records; it preserves `get_params(ctx)` iteration order for included records.
- Automatic `--help` participation in sorting is not shown.
