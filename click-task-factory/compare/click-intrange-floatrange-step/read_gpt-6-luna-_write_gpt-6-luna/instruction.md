# IntRange and FloatRange Step Validation

## Summary
Add an optional `step` constraint to `click.IntRange` and `click.FloatRange`. A value must satisfy the range’s existing minimum and maximum rules and then be a multiple of the configured step. This lets a command restrict numeric inputs to fixed increments without changing behavior when no step is configured.

## API
```python
from click import FloatRange, IntRange

IntRange(
    min=None,
    max=None,
    min_open=False,
    max_open=False,
    clamp=False,
    step=None,
)

FloatRange(
    min=None,
    max=None,
    min_open=False,
    max_open=False,
    clamp=False,
    step=None,
)
```

`step` is optional and defaults to `None`. For `IntRange`, it must be a positive integer, excluding booleans. For `FloatRange`, it must be a positive, finite built-in integer or float, excluding booleans; integer steps are accepted and treated as floats.

## Behaviour
1. With `step=None`, each range behaves exactly as it does currently.
2. With a step configured, the value is converted using the range’s existing conversion rules and checked against its existing minimum and maximum bounds first.
3. If a value violates a minimum or maximum bound, the existing range error takes precedence over step validation.
4. If `clamp=True` and the existing range behavior clamps an out-of-bounds value, validate the clamped value against the step.
5. After the existing bound checks, `IntRange` accepts a value only when `value % step == 0`.
6. After the existing bound checks, `FloatRange` accepts a value only when `math.isclose(value / step, round(value / step), rel_tol=0, abs_tol=1e-9)`. A non-finite quotient is not a multiple of the step.
7. When step validation fails, the parameter type fails with a `BadParameter` whose message identifies the converted value and the step, for example `7 is not a multiple of 5` or `0.3 is not a multiple of 0.1`.
8. Step validation applies to every value processed by the parameter, regardless of whether it came from the command line, an environment variable, a default, or a prompt.
9. An invalid step is rejected when the range is constructed. `IntRange` rejects non-integers, booleans, and integers less than or equal to zero. `FloatRange` rejects booleans, non-numeric values, non-finite values, and values less than or equal to zero.
10. `FloatRange` continues to reject `clamp=True` when either bound is open, regardless of whether a step is configured.

## Errors
- When `IntRange` is constructed with a step that is not a positive integer (including a boolean), raise `TypeError` with the exact message `step must be a positive integer.`
- When `FloatRange` is constructed with a step that is not a positive finite built-in integer or float (including a boolean), or that is less than or equal to zero, raise `TypeError` with the exact message `step must be a positive finite number.`
- When `FloatRange` is constructed with `clamp=True` and either bound is open, raise the existing `TypeError` with the exact message `Clamping is not supported for open bounds.`
- When an `IntRange` value fails step validation, raise `BadParameter`. For a parameter named `--count` and value `7` with step `5`, the exception message is `Invalid value for '--count': 7 is not a multiple of 5`, and the user sees the `Error:` line `Error: Invalid value for '--count': 7 is not a multiple of 5`.
- When a `FloatRange` value fails step validation, raise `BadParameter`. For a parameter named `--amount` and value `0.3` with step `0.1`, the exception message is `Invalid value for '--amount': 0.3 is not a multiple of 0.1`, and the user sees the `Error:` line `Error: Invalid value for '--amount': 0.3 is not a multiple of 0.1`.

## Examples
```python
import click
from click.testing import CliRunner

@click.command()
@click.option("--count", type=click.IntRange(min=0, step=5))
def cli(count):
    click.echo(count)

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
@click.option("--amount", type=click.FloatRange(min=0.0, step=0.1))
def cli(amount):
    click.echo(amount)

result = CliRunner().invoke(cli, ["--amount", "0.3"])

assert result.exit_code == 0
assert result.output == "0.3\n"
```

## Constraints
- Code that constructs either range without `step` must retain its current behavior, including conversion, clamping, help output, and error messages.
- Existing minimum and maximum checks and their errors must remain unchanged; they take precedence over step validation.
- The change must not alter command behavior, output, or errors for code that does not configure `step`.
- Use only the Python standard library; no new dependencies.
