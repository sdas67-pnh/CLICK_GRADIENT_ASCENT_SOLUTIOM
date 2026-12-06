import math

import click
import pytest
from click.testing import CliRunner


def test_int_range_accepts_multiples_and_reports_non_multiple():
    @click.command()
    @click.option("--count", type=click.IntRange(step=5))
    def cli(count):
        click.echo(count)

    runner = CliRunner()

    result = runner.invoke(cli, ["--count", "10"])
    assert result.exit_code == 0
    assert result.output == "10\n"

    result = runner.invoke(cli, ["--count", "7"])
    assert result.exit_code == 2
    assert result.output == (
        "Usage: cli [OPTIONS]\n"
        "Try 'cli --help' for help.\n"
        "\n"
        "Error: Invalid value for '--count': 7 is not a multiple of 5\n"
    )


def test_int_range_accepts_negative_multiples_and_zero():
    @click.command()
    @click.option("--count", type=click.IntRange(step=5))
    def cli(count):
        click.echo(count)

    runner = CliRunner()

    result = runner.invoke(cli, ["--count=-10"])
    assert result.exit_code == 0
    assert result.output == "-10\n"

    result = runner.invoke(cli, ["--count", "0"])
    assert result.exit_code == 0
    assert result.output == "0\n"


def test_float_range_accepts_decimal_multiples_and_reports_non_multiple():
    @click.command()
    @click.option("--amount", type=click.FloatRange(step=0.1))
    def cli(amount):
        click.echo(amount)

    runner = CliRunner()

    result = runner.invoke(cli, ["--amount", "0.3"])
    assert result.exit_code == 0
    assert result.output == "0.3\n"

    result = runner.invoke(cli, ["--amount", "0.35"])
    assert result.exit_code == 2
    assert result.output == (
        "Usage: cli [OPTIONS]\n"
        "Try 'cli --help' for help.\n"
        "\n"
        "Error: Invalid value for '--amount': 0.35 is not a multiple of 0.1\n"
    )


def test_float_range_uses_tolerance_on_the_quotient():
    @click.command()
    @click.option("--amount", type=click.FloatRange(step=0.1))
    def cli(amount):
        click.echo(amount)

    result = CliRunner().invoke(cli, ["--amount", "0.30000000005"])
    assert result.exit_code == 0
    assert result.output == "0.30000000005\n"


def test_float_range_rejects_a_non_finite_quotient():
    @click.command()
    @click.option("--amount", type=click.FloatRange(step=5e-324))
    def cli(amount):
        click.echo(amount)

    result = CliRunner().invoke(cli, ["--amount", "1e308"])
    assert result.exit_code == 2
    assert result.output == (
        "Usage: cli [OPTIONS]\n"
        "Try 'cli --help' for help.\n"
        "\n"
        "Error: Invalid value for '--amount': 1e+308 is not a multiple of 5e-324\n"
    )


def test_int_range_rejects_invalid_steps():
    invalid_steps = [0, -1, True, 1.0, "5"]

    for step in invalid_steps:
        with pytest.raises(TypeError) as exc_info:
            click.IntRange(step=step)

        assert str(exc_info.value) == "step must be a positive integer."


def test_float_range_rejects_invalid_steps():
    invalid_steps = [
        True,
        0,
        -1,
        math.inf,
        math.nan,
        "0.1",
        10**10000,
    ]

    for step in invalid_steps:
        with pytest.raises(TypeError) as exc_info:
            click.FloatRange(step=step)

        assert str(exc_info.value) == "step must be a positive finite number."


def test_float_range_open_bound_clamping_error_precedes_step_validation():
    with pytest.raises(TypeError) as exc_info:
        click.FloatRange(min=0, min_open=True, clamp=True, step=0)

    assert str(exc_info.value) == "Clamping is not supported for open bounds."


def test_int_range_checks_clamped_values_and_preserves_bound_failures():
    @click.command()
    @click.option(
        "--count",
        type=click.IntRange(min=0, max=10, clamp=True, step=5),
    )
    def cli(count):
        click.echo(count)

    runner = CliRunner()

    result = runner.invoke(cli, ["--count", "12"])
    assert result.exit_code == 0
    assert result.output == "10\n"

    @click.command()
    @click.option("--count", type=click.IntRange(min=0, max=10, step=5))
    def unclamped_cli(count):
        click.echo(count)

    result = runner.invoke(unclamped_cli, ["--count", "12"])
    assert result.exit_code == 2
    assert "Error: Invalid value for '--count':" in result.output
    assert "is not a multiple of" not in result.output


def test_int_range_checks_declared_defaults():
    @click.command()
    @click.option("--count", type=click.IntRange(step=5), default=7)
    def cli(count):
        click.echo(count)

    result = CliRunner().invoke(cli, [])
    assert result.exit_code == 2
    assert result.output == (
        "Usage: cli [OPTIONS]\n"
        "Try 'cli --help' for help.\n"
        "\n"
        "Error: Invalid value for '--count': 7 is not a multiple of 5\n"
    )


def test_int_range_checks_environment_values():
    @click.command()
    @click.option("--count", type=click.IntRange(step=5), envvar="COUNT")
    def cli(count):
        click.echo(count)

    result = CliRunner().invoke(cli, [], env={"COUNT": "7"})
    assert result.exit_code == 2
    assert result.output == (
        "Usage: cli [OPTIONS]\n"
        "Try 'cli --help' for help.\n"
        "\n"
        "Error: Invalid value for '--count': 7 is not a multiple of 5\n"
    )


def test_int_range_checks_each_value_for_multiple_options():
    @click.command()
    @click.option("--count", type=click.IntRange(step=5), multiple=True)
    def cli(count):
        click.echo(count)

    runner = CliRunner()

    result = runner.invoke(cli, ["--count", "5", "--count", "10"])
    assert result.exit_code == 0
    assert result.output == "(5, 10)\n"

    result = runner.invoke(cli, ["--count", "5", "--count", "7"])
    assert result.exit_code == 2
    assert "Error: Invalid value for '--count': 7 is not a multiple of 5\n" in result.output
