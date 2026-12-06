import click
from click.testing import CliRunner
import pytest


def test_splits_each_repeated_command_line_value_and_converts_pieces():
    @click.command()
    @click.option("--number", multiple=True, split=",", type=int)
    def cli(number):
        click.echo(repr(number))

    result = CliRunner().invoke(
        cli, ["--number", "1,2", "--number", "3"]
    )

    assert result.exit_code == 0
    assert result.output == "(1, 2, 3)\n"


def test_split_uses_exact_multichar_delimiter_without_trimming():
    @click.command()
    @click.option("--tag", multiple=True, split="::")
    def cli(tag):
        click.echo(repr(tag))

    result = CliRunner().invoke(cli, ["--tag", " a::b ::c "])

    assert result.exit_code == 0
    assert result.output == "(' a', 'b ', 'c ')\n"


def test_split_preserves_empty_pieces_at_delimiter_boundaries():
    @click.command()
    @click.option("--tag", multiple=True, split=",")
    def cli(tag):
        click.echo(repr(tag))

    result = CliRunner().invoke(cli, ["--tag", ",a,"])

    assert result.exit_code == 0
    assert result.output == "('', 'a', '')\n"


def test_splits_environment_variable_value():
    @click.command()
    @click.option("--tag", multiple=True, split=",", envvar="TAGS")
    def cli(tag):
        click.echo(repr(tag))

    result = CliRunner().invoke(cli, [], env={"TAGS": "a,b,c"})

    assert result.exit_code == 0
    assert result.output == "('a', 'b', 'c')\n"


def test_empty_environment_variable_produces_one_empty_piece():
    @click.command()
    @click.option("--tag", multiple=True, split=",", envvar="TAGS")
    def cli(tag):
        click.echo(repr(tag))

    result = CliRunner().invoke(cli, [], env={"TAGS": ""})

    assert result.exit_code == 0
    assert result.output == "('',)\n"


def test_multiple_default_is_not_split():
    @click.command()
    @click.option("--tag", multiple=True, split=",", default=("a,b",))
    def cli(tag):
        click.echo(repr(tag))

    result = CliRunner().invoke(cli, [])

    assert result.exit_code == 0
    assert result.output == "('a,b',)\n"


def test_non_string_split_raises_type_error_with_exact_message():
    with pytest.raises(TypeError, match=r"^split must be a string$"):
        click.Option(["--tag"], multiple=True, split=1)


def test_empty_split_raises_value_error_before_other_configuration_errors():
    with pytest.raises(ValueError, match=r"^split delimiter must not be empty$"):
        click.Option(["--tag"], multiple=False, is_flag=True, split="")


def test_split_requires_multiple_true_before_flag_validation():
    with pytest.raises(TypeError, match=r"^split requires multiple=True$"):
        click.Option(["--tag"], multiple=False, is_flag=True, split=",")


def test_split_is_rejected_for_flag_and_count_options():
    with pytest.raises(
        TypeError, match=r"^split requires a value-taking option$"
    ):
        click.Option(["--tag"], multiple=True, is_flag=True, split=",")

    with pytest.raises(
        TypeError, match=r"^split requires a value-taking option$"
    ):
        click.Option(["--count"], multiple=True, count=True, split=",")
