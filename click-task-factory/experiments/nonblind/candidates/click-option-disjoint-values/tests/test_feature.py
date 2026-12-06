import click
from click.testing import CliRunner
import pytest


def test_non_overlapping_values_parse_normally():
    @click.command()
    @click.option("--include", multiple=True, disjoint_with="exclude")
    @click.option("--exclude", multiple=True)
    def cli(include, exclude):
        click.echo(f"{include} {exclude}")

    result = CliRunner().invoke(cli, ["--include", "a"])

    assert result.exit_code == 0
    assert result.output == "('a',) ()\n"


def test_single_overlap_has_exact_error_output():
    @click.command()
    @click.option("--include", multiple=True, disjoint_with="exclude")
    @click.option("--exclude", multiple=True)
    def cli(include, exclude):
        pass

    result = CliRunner().invoke(
        cli, ["--include", "a", "--exclude", "a"]
    )

    assert result.exit_code == 2
    assert result.output == (
        "Usage: cli [OPTIONS]\n"
        "Try 'cli --help' for help.\n"
        "\n"
        "Error: Invalid value for '--include': value 'a' also appears in '--exclude'\n"
    )


def test_multiple_overlaps_are_unique_and_follow_include_order():
    @click.command()
    @click.option("--include", multiple=True, disjoint_with="exclude")
    @click.option("--exclude", multiple=True)
    def cli(include, exclude):
        pass

    result = CliRunner().invoke(
        cli,
        [
            "--include", "a",
            "--include", "b",
            "--include", "a",
            "--exclude", "b",
            "--exclude", "a",
        ],
    )

    assert result.exit_code == 2
    assert result.output == (
        "Usage: cli [OPTIONS]\n"
        "Try 'cli --help' for help.\n"
        "\n"
        "Error: Invalid value for '--include': values 'a', 'b' also appear in '--exclude'\n"
    )


def test_overlap_compares_converted_values():
    @click.command()
    @click.option("--include", multiple=True, type=int, disjoint_with="exclude")
    @click.option("--exclude", multiple=True, type=int)
    def cli(include, exclude):
        pass

    result = CliRunner().invoke(
        cli, ["--include", "01", "--include", "1", "--exclude", "1"]
    )

    assert result.exit_code == 2
    assert result.output == (
        "Usage: cli [OPTIONS]\n"
        "Try 'cli --help' for help.\n"
        "\n"
        "Error: Invalid value for '--include': value 1 also appears in '--exclude'\n"
    )


def test_disjoint_with_requires_multiple_at_construction():
    with pytest.raises(
        TypeError, match=r"^disjoint_with requires multiple=True$"
    ):
        click.Option(["--include"], disjoint_with="exclude")


def test_missing_reference_raises_exact_type_error():
    @click.command()
    @click.option("--include", multiple=True, disjoint_with="exclude")
    def cli(include):
        pass

    result = CliRunner().invoke(cli, [])

    assert result.exit_code == 1
    assert isinstance(result.exception, TypeError)
    assert str(result.exception) == (
        "Option '--include' disjoint_with='exclude' does not match an option on this command."
    )


def test_reference_to_single_value_option_raises_exact_type_error():
    @click.command()
    @click.option("--include", multiple=True, disjoint_with="exclude")
    @click.option("--exclude")
    def cli(include, exclude):
        pass

    result = CliRunner().invoke(cli, [])

    assert result.exit_code == 1
    assert isinstance(result.exception, TypeError)
    assert str(result.exception) == (
        "Option '--include' disjoint_with='exclude' must refer to an option with multiple=True."
    )


def test_help_does_not_validate_a_missing_reference():
    @click.command()
    @click.option("--include", multiple=True, disjoint_with="exclude")
    def cli(include):
        pass

    result = CliRunner().invoke(cli, ["--help"])

    assert result.exit_code == 0
    assert "Usage: cli [OPTIONS]" in result.output
    assert "--include TEXT" in result.output


def test_nonempty_defaults_are_checked_for_overlap():
    @click.command()
    @click.option(
        "--include",
        multiple=True,
        default=("a",),
        disjoint_with="exclude",
    )
    @click.option("--exclude", multiple=True, default=("a",))
    def cli(include, exclude):
        pass

    result = CliRunner().invoke(cli, [])

    assert result.exit_code == 2
    assert result.output == (
        "Usage: cli [OPTIONS]\n"
        "Try 'cli --help' for help.\n"
        "\n"
        "Error: Invalid value for '--include': value 'a' also appears in '--exclude'\n"
    )
