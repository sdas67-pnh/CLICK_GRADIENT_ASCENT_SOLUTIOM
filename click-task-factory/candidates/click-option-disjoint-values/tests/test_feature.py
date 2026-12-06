import click
from click.testing import CliRunner
import pytest


def test_option_requires_multiple_when_disjoint_with_is_set():
    with pytest.raises(
        TypeError, match=r"^disjoint_with requires multiple=True$"
    ):
        click.Option(
            ["--include"],
            multiple=False,
            disjoint_with="exclude",
        )


def test_option_decorator_requires_multiple_when_disjoint_with_is_set():
    with pytest.raises(
        TypeError, match=r"^disjoint_with requires multiple=True$"
    ):

        @click.command()
        @click.option(
            "--include",
            multiple=False,
            disjoint_with="exclude",
        )
        def cli(include):
            pass


def test_missing_reference_raises_type_error_when_parsing():
    @click.command()
    @click.option("--include", multiple=True, disjoint_with="exclude")
    def cli(include):
        pass

    result = CliRunner().invoke(cli, [])

    assert isinstance(result.exception, TypeError)
    assert str(result.exception) == (
        "Option '--include' disjoint_with='exclude' does not match an option "
        "on this command."
    )


def test_self_reference_raises_type_error_when_parsing():
    @click.command()
    @click.option("--include", multiple=True, disjoint_with="include")
    def cli(include):
        pass

    result = CliRunner().invoke(cli, [])

    assert isinstance(result.exception, TypeError)
    assert str(result.exception) == (
        "Option '--include' disjoint_with='include' must refer to a different "
        "option."
    )


def test_reference_to_non_multiple_option_raises_type_error():
    @click.command()
    @click.option("--include", multiple=True, disjoint_with="exclude")
    @click.option("--exclude")
    def cli(include, exclude):
        pass

    result = CliRunner().invoke(cli, [])

    assert isinstance(result.exception, TypeError)
    assert str(result.exception) == (
        "Option '--include' disjoint_with='exclude' must refer to an option "
        "with multiple=True."
    )


def test_single_overlapping_value_has_exact_error_output():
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
        "Error: Invalid value for '--include': value 'a' also appears in "
        "'--exclude'\n"
    )


def test_multiple_overlaps_are_distinct_and_follow_declaring_value_order():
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
        "Error: Invalid value for '--include': values 'a', 'b' also appear "
        "in '--exclude'\n"
    )


def test_overlap_is_checked_after_values_are_converted():
    @click.command()
    @click.option(
        "--include",
        multiple=True,
        type=int,
        disjoint_with="exclude",
    )
    @click.option("--exclude", multiple=True, type=int)
    def cli(include, exclude):
        pass

    result = CliRunner().invoke(
        cli, ["--include", "01", "--exclude", "1"]
    )

    assert result.exit_code == 2
    assert result.output == (
        "Usage: cli [OPTIONS]\n"
        "Try 'cli --help' for help.\n"
        "\n"
        "Error: Invalid value for '--include': value 1 also appears in "
        "'--exclude'\n"
    )


def test_overlapping_values_from_defaults_are_rejected():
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
        "Error: Invalid value for '--include': value 'a' also appears in "
        "'--exclude'\n"
    )


def test_overlapping_values_from_environment_are_rejected():
    @click.command()
    @click.option(
        "--include",
        multiple=True,
        envvar="INCLUDE",
        disjoint_with="exclude",
    )
    @click.option("--exclude", multiple=True)
    def cli(include, exclude):
        pass

    result = CliRunner().invoke(
        cli,
        ["--exclude", "a"],
        env={"INCLUDE": "a"},
    )

    assert result.exit_code == 2
    assert result.output == (
        "Usage: cli [OPTIONS]\n"
        "Try 'cli --help' for help.\n"
        "\n"
        "Error: Invalid value for '--include': value 'a' also appears in "
        "'--exclude'\n"
    )


def test_help_skips_reference_validation():
    @click.command()
    @click.option("--include", multiple=True, disjoint_with="missing")
    def cli(include):
        pass

    result = CliRunner().invoke(cli, ["--help"])

    assert result.exit_code == 0
    assert result.output.startswith("Usage: cli [OPTIONS]\n")
    assert "--include" in result.output
    assert "Error:" not in result.output


def test_non_overlapping_values_are_accepted():
    @click.command()
    @click.option("--include", multiple=True, disjoint_with="exclude")
    @click.option("--exclude", multiple=True)
    def cli(include, exclude):
        click.echo(f"{include} {exclude}")

    result = CliRunner().invoke(
        cli, ["--include", "a", "--exclude", "b"]
    )

    assert result.exit_code == 0
    assert result.output == "('a',) ('b',)\n"
