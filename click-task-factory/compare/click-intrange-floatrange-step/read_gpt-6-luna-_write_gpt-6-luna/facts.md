## Current API
- `IntRange` inherits `_NumberRangeBase.__init__(min=None, max=None, min_open=False, max_open=False, clamp=False)`. The generic annotations are `_FloatValueT_co | None` for `min` and `max`.
- `FloatRange.__init__(min: float | None = None, max: float | None = None, min_open: bool = False, max_open: bool = False, clamp: bool = False) -> None`.
- Neither shown signature has a `step` parameter.

## How errors look today
- The excerpts do not show the range validation messages, so the exact `Error:` text for an `IntRange` or `FloatRange` failure is **not shown**.
- With a parameter hint, `BadParameter` formats the line as `Invalid value for {param_hint}: {message}`. Without a parameter or hint, it uses `Invalid value: {message}`.
- A parameter’s hint joins its option names as quoted names separated by ` / `. An option with `show_envvar` and an envvar appends `(env var: '...')` or the quoted envvar list. Actual names and messages are **not shown**.

## Existing behaviour that must stay
- The constructor defaults shown are `None`, `False`, and `False` as listed above; no step-related behavior is shown.
- `FloatRange` raises `TypeError("Clamping is not supported for open bounds.")` when either bound is open and `clamp` is true.
- Option envvar hints are included only when `show_envvar` is true and `envvar` is set. Help-option hints in usage errors are shown when the context has a help option; further help output is **not shown**.
- Counting behavior is **not shown**.

## Corrections to the idea
- The proposed signatures with `step=None` are not the current signatures shown here.
- The proposed multiple-validation rules, messages, and step-construction checks are **not shown** in the current source excerpts.
