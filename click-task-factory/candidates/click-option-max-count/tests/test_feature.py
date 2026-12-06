import inspect

import click
import pytest
from click.testing import CliRunner


def test_count_at_maximum_and_omitted_count_are_accepted():
    @click.command()
    @click.option("-v", "--verbose", count=True, max_count=3)
    def cli(verbose):
        click.echo(verbose)

    runner = CliRunner()

    at_limit = runner.invoke(cli, ["-vvv"])
    assert at_limit.exit_code == 0
    assert at_limit.output == "3\n"

    omitted = runner.invoke(cli, [])
    assert omitted.exit_code == 0
    assert omitted.output == "0\n"


def test_count_above_maximum_has_exact_error_output():
    @click.command()
    @click.option("-v", "--verbose", count=True, max_count=3)
    def cli(verbose):
        click.echo(verbose)

    result = CliRunner().invoke(cli, ["-vvvv"])

    assert result.exit_code == 2
    assert result.output == (
        "Usage: cli [OPTIONS]\n"
        "Try 'cli --help' for help.\n"
        "\n"
        "Error: Invalid value for '-v' / '--verbose': count 4 exceeds maximum 3\n"
    )


def test_environment_variable_count_is_checked_against_maximum():
    @click.command()
    @click.option("-v", "--verbose", count=True, max_count=3, envvar="VERBOSE")
    def cli(verbose):
        click.echo(verbose)

    result = CliRunner().invoke(cli, [], env={"VERBOSE": "4"})

    assert result.exit_code == 2
    assert result.output == (
        "Usage: cli [OPTIONS]\n"
        "Try 'cli --help' for help.\n"
        "\n"
        "Error: Invalid value for '-v' / '--verbose': count 4 exceeds maximum 3\n"
    )


def test_explicit_default_count_is_checked_against_maximum():
    @click.command()
    @click.option("-v", "--verbose", count=True, max_count=3, default=4)
    def cli(verbose):
        click.echo(verbose)

    result = CliRunner().invoke(cli, [])

    assert result.exit_code == 2
    assert result.output == (
        "Usage: cli [OPTIONS]\n"
        "Try 'cli --help' for help.\n"
        "\n"
        "Error: Invalid value for '-v' / '--verbose': count 4 exceeds maximum 3\n"
    )


def test_max_count_requires_count_option():
    with pytest.raises(TypeError, match="^max_count is only valid when count=True$"):
        click.Option(["--verbose"], max_count=3)


@pytest.mark.parametrize("max_count", [0, -1, 1.5, True, False])
def test_max_count_must_be_a_positive_non_boolean_integer(max_count):
    with pytest.raises(
        TypeError, match="^max_count must be a positive integer$"
    ):
        click.Option(["--verbose"], count=True, max_count=max_count)


def test_invalid_max_count_validation_precedes_count_requirement():
    with pytest.raises(
        TypeError, match="^max_count must be a positive integer$"
    ):
        click.Option(["--verbose"], count=False, max_count=0)


def test_help_bypasses_count_limit_and_does_not_display_maximum():
    @click.command()
    @click.option("-v", "--verbose", count=True, max_count=3)
    def cli(verbose):
        click.echo(verbose)

    runner = CliRunner()

    too_many = runner.invoke(cli, ["-vvvv"])
    assert too_many.exit_code == 2
    assert "count 4 exceeds maximum 3" in too_many.output

    help_result = runner.invoke(cli, ["--help"])
    assert help_result.exit_code == 0
    assert "Usage: cli [OPTIONS]" in help_result.output
    assert "-v, --verbose" in help_result.output
    assert "max_count" not in help_result.output
