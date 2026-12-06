import click
from click.testing import CliRunner
import pytest


def test_count_at_maximum_is_accepted():
    @click.command()
    @click.option("-v", "--verbose", count=True, max_count=3)
    def cli(verbose):
        click.echo(verbose)

    result = CliRunner().invoke(cli, ["-vvv"])

    assert result.exit_code == 0
    assert result.output == "3\n"


def test_count_above_maximum_reports_exact_error():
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


def test_max_count_is_rejected_for_non_count_option():
    with pytest.raises(
        TypeError, match="^max_count is only valid when count=True$"
    ):
        click.Option(["--value"], max_count=3)


@pytest.mark.parametrize("max_count", [0, -1, 1.5, True, False, "3"])
def test_max_count_must_be_a_positive_non_boolean_integer(max_count):
    with pytest.raises(
        TypeError, match="^max_count must be a positive integer$"
    ):
        click.Option(["--verbose"], count=True, max_count=max_count)


def test_invalid_max_count_validation_precedes_count_requirement():
    with pytest.raises(
        TypeError, match="^max_count must be a positive integer$"
    ):
        click.Option(["--value"], count=False, max_count=0)


def test_environment_variable_count_is_limited():
    @click.command()
    @click.option(
        "-v",
        "--verbose",
        count=True,
        max_count=3,
        envvar="VERBOSE",
        show_envvar=True,
    )
    def cli(verbose):
        click.echo(verbose)

    result = CliRunner().invoke(cli, [], env={"VERBOSE": "4"})

    assert result.exit_code == 2
    assert "VERBOSE" in result.output
    assert "count 4 exceeds maximum 3" in result.output


def test_explicit_default_count_is_limited():
    @click.command()
    @click.option("-v", "--verbose", count=True, max_count=3, default=4)
    def cli(verbose):
        click.echo(verbose)

    result = CliRunner().invoke(cli)

    assert result.exit_code == 2
    assert result.output == (
        "Usage: cli [OPTIONS]\n"
        "Try 'cli --help' for help.\n"
        "\n"
        "Error: Invalid value for '-v' / '--verbose': count 4 exceeds maximum 3\n"
    )


def test_unsupplied_count_defaults_to_zero_with_maximum():
    @click.command()
    @click.option("-v", "--verbose", count=True, max_count=3)
    def cli(verbose):
        click.echo(verbose)

    result = CliRunner().invoke(cli)

    assert result.exit_code == 0
    assert result.output == "0\n"


def test_count_does_not_accumulate_across_invocations():
    @click.command()
    @click.option("-v", "--verbose", count=True, max_count=3)
    def cli(verbose):
        click.echo(verbose)

    runner = CliRunner()
    first = runner.invoke(cli, ["-vv"])
    second = runner.invoke(cli, ["-v"])

    assert first.exit_code == 0
    assert first.output == "2\n"
    assert second.exit_code == 0
    assert second.output == "1\n"


def test_help_is_unchanged_and_takes_precedence_over_limit_validation():
    @click.command(name="cli")
    @click.option("-v", "--verbose", count=True, default=4)
    def without_maximum(verbose):
        click.echo(verbose)

    @click.command(name="cli")
    @click.option("-v", "--verbose", count=True, max_count=3, default=4)
    def with_maximum(verbose):
        click.echo(verbose)

    runner = CliRunner()
    baseline = runner.invoke(without_maximum, ["--help"])
    result = runner.invoke(with_maximum, ["--help"])

    assert baseline.exit_code == 0
    assert result.exit_code == 0
    assert result.output == baseline.output
