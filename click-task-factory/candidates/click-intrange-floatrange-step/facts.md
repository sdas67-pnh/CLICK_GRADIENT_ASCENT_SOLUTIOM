## Current API
- `IntRange` inherits `_NumberRangeBase.__init__(min=None, max=None, min_open=False, max_open=False, clamp=False)`. It has no `step` parameter in the shown source.
- `FloatRange.__init__(min: float | None = None, max: float | None = None, min_open: bool = False, max_open: bool = False, clamp: bool = False)`. It has no `step` parameter in the shown source.

## How errors look today
- The current range-specific error messages are **not shown**.
- `BadParameter.format_message` returns `Invalid value: {message}` when neither a parameter hint nor a parameter is available. With a hint or parameter, it returns `Invalid value for {param_hint}: {message}`. The concrete hint and message for a range failure are **not shown**.
- Option hints join option names with ` / `, quoting each name. If `show_envvar` is enabled and an envvar is set, the hint adds ` (env var: '…')` (or quotes and joins multiple envvars). Concrete option names and envvars are **not shown**.

## Existing behaviour that must stay
- The shown defaults for both range types are `min=None`, `max=None`, `min_open=False`, `max_open=False`, and `clamp=False`.
- `FloatRange` raises `TypeError("Clamping is not supported for open bounds.")` when either bound is open and `clamp=True`.
- Error help hints, when available, use the longest help-option name. Counting behaviour is **not shown**.

## Corrections to the idea
- The shown current `IntRange` and `FloatRange` APIs do not include `step`; adding it would change their signatures.
- The proposed multiple-check behaviour, validation rules, and example range error messages are **not shown** in the supplied source.
