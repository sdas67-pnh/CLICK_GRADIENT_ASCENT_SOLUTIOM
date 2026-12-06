import click
from click.testing import CliRunner
import pytest


def test_int_range_accepts_zero_and_negative_multiples():
    @click.command()
    @click.option("--count", type=click.IntRange(step=5))
    def cli(count):
        click.echo(count)

    runner = CliRunner()

    for value in ("0", "-10"):
        result = runner.invoke(cli, ["--count", value])
        assert result.exit_code == 0
        assert result.output == f"{value}\n"


def test_int_range_reports_non_multiple_with_exact_cli_error():
    @click.command()
    @click.option("--count", type=click.IntRange(step=5))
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


def test_int_range_rejects_invalid_step_values():
    for step in (0, -1, True, 1.5, "5"):
        with pytest.raises(TypeError) as exc_info:
            click.IntRange(step=step)

        assert str(exc_info.value) == "step must be a positive integer."


def test_float_range_accepts_values_within_quotient_tolerance():
    @click.command()
    @click.option("--amount", type=click.FloatRange(step=0.1))
    def cli(amount):
        click.echo(amount)

    runner = CliRunner()

    for value in ("0.3", "0.30000000005"):
        result = runner.invoke(cli, ["--amount", value])
        assert result.exit_code == 0


def test_float_range_rejects_value_outside_quotient_tolerance():
    @click.command()
    @click.option("--amount", type=click.FloatRange(step=0.1))
    def cli(amount):
        click.echo(amount)

    result = CliRunner().invoke(cli, ["--amount", "0.3000000002"])

    assert result.exit_code == 2
    assert result.output == (
        "Usage: cli [OPTIONS]\n"
        "Try 'cli --help' for help.\n"
        "\n"
        "Error: Invalid value for '--amount': "
        "0.3000000002 is not a multiple of 0.1\n"
    )


def test_float_range_rejects_invalid_step_values():
    for step in (
        True,
        False,
        0,
        -1,
        float("inf"),
        float("nan"),
        "0.1",
        object(),
        10**400,
    ):
        with pytest.raises(TypeError) as exc_info:
            click.FloatRange(step=step)

        assert str(exc_info.value) == "step must be a positive finite number."


def test_int_range_clamps_before_checking_step():
    @click.command()
    @click.option(
        "--count",
        type=click.IntRange(min=0, max=10, clamp=True, step=5),
    )
    def cli(count):
        click.echo(count)

    result = CliRunner().invoke(cli, ["--count", "12"])

    assert result.exit_code == 0
    assert result.output == "10\n"


def test_int_range_checks_step_on_the_clamped_value():
    @click.command()
    @click.option(
        "--count",
        type=click.IntRange(max=9, clamp=True, step=5),
    )
    def cli(count):
        click.echo(count)

    result = CliRunner().invoke(cli, ["--count", "12"])

    assert result.exit_code == 2
    assert "Error: Invalid value for '--count': 9 is not a multiple of 5\n" in result.output


def test_int_range_bound_failure_precedes_step_failure():
    @click.command()
    @click.option("--count", type=click.IntRange(min=10, step=5))
    def cli(count):
        click.echo(count)

    result = CliRunner().invoke(cli, ["--count", "7"])

    assert result.exit_code == 2
    assert "is not a multiple of" not in result.output


def test_int_range_checks_environment_variable_values():
    @click.command()
    @click.option("--count", envvar="COUNT", type=click.IntRange(step=5))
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


def test_int_range_checks_declared_default_values():
    @click.command()
    @click.option("--count", default=7, type=click.IntRange(step=5))
    def cli(count):
        click.echo(count)

    result = CliRunner().invoke(cli, [])

    assert result.exit_code == 2
    assert "Error: Invalid value for '--count': 7 is not a multiple of 5\n" in result.output


def test_int_range_checks_each_value_of_multiple_option():
    @click.command()
    @click.option("--count", multiple=True, type=click.IntRange(step=5))
    def cli(count):
        click.echo(",".join(map(str, count)))

    result = CliRunner().invoke(cli, ["--count", "5", "--count", "7"])

    assert result.exit_code == 2
    assert "Error: Invalid value for '--count': 7 is not a multiple of 5\n" in result.output


def test_float_range_conversion_failure_precedes_step_validation():
    @click.command()
    @click.option("--amount", type=click.FloatRange(step=0.1))
    def cli(amount):
        click.echo(amount)

    result = CliRunner().invoke(cli, ["--amount", ""])

    assert result.exit_code == 2
    assert "is not a multiple of" not in result.output


def test_float_range_open_bound_clamping_error_precedes_step_validation():
    with pytest.raises(TypeError) as exc_info:
        click.FloatRange(min=0, min_open=True, clamp=True, step=0)

    assert str(exc_info.value) == "Clamping is not supported for open bounds."


