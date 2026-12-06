# IntRange and FloatRange Step Validation

## Summary
Add an optional step to `IntRange` and `FloatRange` so a range can require values to be multiples of a specified positive number. This lets command authors validate fixed increments, such as counts in groups of five or decimal values in tenths, using the existing parameter types.

## API
```python
from click import IntRange, FloatRange

IntRange(min=None, max=None, min_open=False, max_open=False, clamp=False, step=None)
FloatRange(min=None, max=None, min_open=False, max_open=False, clamp=False, step=None)
```

`step` sets the required multiple, anchored at zero. For `IntRange`, it must be a positive built-in integer and cannot be a boolean. For `FloatRange`, it may be a positive finite built-in integer or float, cannot be a boolean, and is treated as a float. The default `None` disables step validation.

## Behaviour
1. When `step` is `None`, each range type behaves exactly as it does without this feature.
2. When `step` is set, the range type first converts the value and applies its existing minimum, maximum, and clamping behavior. It then checks whether the resulting value is a multiple of `step`.
3. `IntRange` accepts a value for step validation exactly when `value % step == 0`. Negative multiples and zero are valid.
4. `FloatRange` accepts a value for step validation exactly when `math.isclose(value / step, round(value / step), rel_tol=0, abs_tol=1e-9)`. The tolerance applies to the quotient, not the original value. A non-finite quotient is not a multiple.
5. A value that fails the step check raises `BadParameter` through the range type’s normal failure mechanism. Its message uses the converted value and step formatted with Python’s `str`; for example, `7 is not a multiple of 5` or `0.3 is not a multiple of 0.1`.
6. Existing minimum and maximum failures take precedence over step failures. If clamping is enabled and the value is outside a bound, step validation applies to the clamped value. If clamping is not enabled, the existing out-of-range failure occurs before step validation.
7. Step validation applies to values regardless of their source, including command-line input, environment variables, context defaults, and declared defaults. A missing value is not checked. For a parameter that accepts multiple values, each converted value is checked separately.
8. Existing conversion failures, such as an empty string that cannot be converted to the range’s numeric type, occur before step validation.
9. Step validation does not change the range type’s usage text or help metavar.

## Errors
- When `IntRange` receives a `step` that is not a positive built-in integer or is a boolean, construction raises `TypeError` with the exact message `step must be a positive integer.` No command runs.
- When `FloatRange` receives a `step` that is a boolean, is not a built-in integer or float, is non-positive, is non-finite, or cannot be represented as a finite float, construction raises `TypeError` with the exact message `step must be a positive finite number.` No command runs.
- When `FloatRange` has an open bound and `clamp=True`, it continues to raise `TypeError` with the exact message `Clamping is not supported for open bounds.` This existing error takes precedence over step validation.
- When a converted value is not a multiple of `step`, the range raises `BadParameter` with a message formed from the converted value and step as described in Behaviour. For a command named `cli` with option `--count` and value `7`, the user sees the exact error line `Error: Invalid value for '--count': 7 is not a multiple of 5`.

## Examples
```python
import click
from click.testing import CliRunner

@click.command()
@click.option("--count", type=click.IntRange(step=5))
def cli(count):
    click.echo(count)

result = CliRunner().invoke(cli, ["--count", "10"])
assert result.exit_code == 0
assert result.output == "10\n"

result = CliRunner().invoke(cli, ["--count", "7"])
assert result.exit_code == 2
assert result.output == (
    "Usage: cli [OPTIONS]\n"
    "Try 'cli --help' for help.\n"
    "\n"
    "Error: Invalid value for '--count': 7 is not a multiple of 5\n"
)
```

```python
import click
from click.testing import CliRunner

@click.command()
@click.option("--amount", type=click.FloatRange(step=0.1))
def cli(amount):
    click.echo(amount)

result = CliRunner().invoke(cli, ["--amount", "0.3"])
assert result.exit_code == 0
assert result.output == "0.3\n"
```

## Constraints
- Code that does not set `step` must retain its existing behavior, including range error messages and clamping behavior.
- Existing defaults for `min`, `max`, `min_open`, `max_open`, and `clamp` must remain unchanged.
- Existing help output, usage text, and error messages for failures unrelated to step validation must remain unchanged.
- Do not add dependencies; use only the standard library.
