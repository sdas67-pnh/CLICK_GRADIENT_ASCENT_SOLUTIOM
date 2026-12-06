# IntRange and FloatRange step validation

## Summary
Add optional step validation to `click.IntRange` and `click.FloatRange`. When configured, a converted value must be a multiple of the step, allowing commands to restrict accepted values to a numeric sequence. Ranges constructed without a step retain their existing behavior.

## API
```python
from click import FloatRange, IntRange

IntRange(min=None, max=None, min_open=False, max_open=False, clamp=False, step=None)
FloatRange(min=None, max=None, min_open=False, max_open=False, clamp=False, step=None)
```

`step` is optional. For `IntRange`, it must be a positive integer. For `FloatRange`, it must be a positive, finite integer or float. A value of `None` disables step validation.

## Behaviour
1. `step=None` leaves conversion, range checking, clamping, help output, and error messages unchanged from the existing range type.
2. A non-`None` step is validated when the range object is constructed. `IntRange` accepts positive integers but not booleans or floats. `FloatRange` accepts positive finite integers or floats but not booleans. The supplied step is not coerced to another type.
3. A step need not fall within the configured minimum and maximum, and it is not anchored to the minimum. Multiples are measured from zero.
4. Values are converted using the existing range type behavior. Conversion failures and minimum or maximum violations take precedence over step validation.
5. If `clamp=True` adjusts a successfully converted value to a range boundary, step validation applies to the clamped value. If clamping is disabled, existing minimum and maximum failures occur before step validation.
6. For `IntRange`, a value passes step validation exactly when `value % step == 0`.
7. For `FloatRange`, a value passes step validation when `math.isclose(value / step, round(value / step), rel_tol=0, abs_tol=1e-9)` is true. If the quotient is not finite, the value fails step validation.
8. A failed step check raises `click.BadParameter` through the range type’s normal failure handling. Its message is formed from the converted value’s Python string representation, followed by ` is not a multiple of `, followed by the step’s Python string representation.
9. Step validation applies to values supplied directly or obtained from defaults or environment variables, just as the existing type conversion does. Empty input is handled by the existing conversion behavior before step validation. Reusing a range object does not change its step or accumulate state.
10. Step validation does not change how the range type is displayed in command help.

## Errors
- When `IntRange` is constructed with a step that is not a positive integer, including a boolean, float, zero, or negative integer, it raises `TypeError` with the exact message `step must be a positive integer.`
- When `FloatRange` is constructed with a step that is a boolean, is not an integer or float, or is not positive and finite, it raises `TypeError` with the exact message `step must be a positive finite number.`
- When a converted value fails step validation, the range raises `BadParameter`. The message is the converted value’s Python string representation, followed by ` is not a multiple of `, followed by the step’s Python string representation. For example, with an option named `--count`, value `7`, and step `5`, the exact `Error:` line is `Error: Invalid value for '--count': 7 is not a multiple of 5`. For an option named `--amount`, value `0.35`, and step `0.1`, the exact `Error:` line is `Error: Invalid value for '--amount': 0.35 is not a multiple of 0.1`. The error uses Click’s normal usage-error output and exit code 2.

## Examples
```python
import click
from click.testing import CliRunner

@click.command()
@click.option("--count", type=click.IntRange(min=1, max=10, step=5))
def cli(count):
    pass

result = CliRunner().invoke(cli, ["--count", "10"])
assert result.exit_code == 0
assert result.output == ""
```

```python
import click
from click.testing import CliRunner

@click.command()
@click.option("--amount", type=click.FloatRange(min=0, max=1, step=0.1))
def cli(amount):
    pass

result = CliRunner().invoke(cli, ["--amount", "0.35"])
assert result.exit_code == 2
assert result.output == (
    "Usage: cli [OPTIONS]\n"
    "Try 'cli --help' for help.\n"
    "\n"
    "Error: Invalid value for '--amount': 0.35 is not a multiple of 0.1\n"
)
```

## Constraints
- Code that constructs either range without `step` must behave exactly as it does today, including existing conversion, clamping, help output, and error messages.
- Existing minimum and maximum checks and their error messages must remain unchanged and take precedence over step failures.
- The change must not affect commands that do not use a stepped range.
- Do not add dependencies; use only the standard library.
