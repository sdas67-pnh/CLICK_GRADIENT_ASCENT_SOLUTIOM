## Current API
- `Command.__init__(self, name, context_settings=None, callback=None, params=None, help=None, epilog=None, short_help=None, options_metavar="[OPTIONS]", add_help_option=True, no_args_is_help=False, hidden=False, deprecated=False) -> None`. There is no `sort_options` parameter in the shown signature.
- `Group.__init__(self, name=None, commands=None, invoke_without_command=False, no_args_is_help=None, subcommand_metavar=None, chain=False, result_callback=None, **kwargs) -> None`. It calls `super().__init__(name, **kwargs)`.
- `Command.format_options(self, ctx, formatter) -> None`; `Group.format_options(self, ctx, formatter) -> None`.

## How errors look today
- The proposed `sort_options` flag has no error behavior shown.
- For an option, `get_error_hint` starts with its option names joined by `" / "` (or its human-readable name if there are none). If `show_envvar` is true and `envvar` is set, it appends ` (env var: '...')`, quoting each variable. `BadParameter.format_message` uses `Invalid value for {param_hint}: {message}`; the concrete option names and message are not shown.

## Existing behaviour that must stay
- `Command.format_options` iterates `get_params(ctx)`, adds only non-`None` help records for non-`Argument` parameters, and writes an `Options` section only if records exist.
- `Group.format_options` calls the command implementation first, then `format_commands`.
- The shown source does not establish whether the automatically added `--help` option is included by `get_params`, or specify its position.
- No option-counting behaviour is shown.

## Corrections to the idea
- `sort_options` is not in the shown `Command` signature; its proposed addition is not current behavior. The shown `Group` signature accepts `**kwargs` and forwards them to `Command`.
- Whether an automatic `--help` option participates in the records is not shown.
