import click
from click.testing import CliRunner
import pytest


def test_decorator_splits_and_converts_repeated_values_in_order():
    @click.command()
    @click.option("--tag", multiple=True, split=",", type=int)
    def cli(tag):
        click.echo(repr(tag))

    result = CliRunner().invoke(
        cli, ["--tag", "1,2", "--tag", "3"]
    )

    assert result.exit_code == 0
    assert result.output == "(1, 2, 3)\n"


def test_multicharacter_delimiter_preserves_whitespace():
    @click.command()
    @click.option("--tag", multiple=True, split="||")
    def cli(tag):
        click.echo(repr(tag))

    result = CliRunner().invoke(cli, ["--tag", " left||right "])

    assert result.exit_code == 0
    assert result.output == "(' left', 'right ')\n"


def test_splitting_preserves_empty_pieces_and_empty_values():
    @click.command()
    @click.option("--tag", multiple=True, split=",")
    def cli(tag):
        click.echo(repr(tag))

    result = CliRunner().invoke(
        cli, ["--tag", ",a,", "--tag", ""]
    )

    assert result.exit_code == 0
    assert result.output == "('', 'a', '', '')\n"


def test_environment_variable_value_is_split():
    @click.command()
    @click.option("--tag", multiple=True, split=",", envvar="TAGS")
    def cli(tag):
        click.echo(repr(tag))

    result = CliRunner().invoke(cli, [], env={"TAGS": "a,,b"})

    assert result.exit_code == 0
    assert result.output == "('a', '', 'b')\n"


def test_empty_environment_variable_produces_one_empty_piece():
    @click.command()
    @click.option("--tag", multiple=True, split=",", envvar="TAGS")
    def cli(tag):
        click.echo(repr(tag))

    result = CliRunner().invoke(cli, [], env={"TAGS": ""})

    assert result.exit_code == 0
    assert result.output == "('',)\n"


def test_default_multiple_values_are_not_split():
    @click.command()
    @click.option(
        "--tag", multiple=True, split=",", default=("a,b",), type=str
    )
    def cli(tag):
        click.echo(repr(tag))

    result = CliRunner().invoke(cli, [])

    assert result.exit_code == 0
    assert result.output == "('a,b',)\n"


def test_splitting_is_independent_across_invocations():
    @click.command()
    @click.option("--tag", multiple=True, split=",")
    def cli(tag):
        click.echo(repr(tag))

    runner = CliRunner()
    first = runner.invoke(cli, ["--tag", "a,b"])
    second = runner.invoke(cli, ["--tag", "c"])

    assert first.exit_code == 0
    assert first.output == "('a', 'b')\n"
    assert second.exit_code == 0
    assert second.output == "('c',)\n"


def test_non_string_split_raises_exact_type_error():
    with pytest.raises(TypeError) as exc_info:
        click.Option(["--tag"], multiple=True, split=1)

    assert str(exc_info.value) == "split must be a string"


def test_empty_split_raises_exact_value_error():
    with pytest.raises(ValueError) as exc_info:
        click.Option(["--tag"], multiple=True, split="")

    assert str(exc_info.value) == "split delimiter must not be empty"


def test_split_requires_multiple_true():
    with pytest.raises(TypeError) as exc_info:
        click.Option(["--tag"], split=",")

    assert str(exc_info.value) == "split requires multiple=True"


def test_split_on_flag_requires_a_value_taking_option():
    with pytest.raises(TypeError) as exc_info:
        click.Option(
            ["--tag"], multiple=True, is_flag=True, split=","
        )

    assert str(exc_info.value) == "split requires a value-taking option"


def test_split_on_count_option_requires_a_value_taking_option():
    with pytest.raises(TypeError) as exc_info:
        click.Option(["-v"], multiple=True, count=True, split=",")

    assert str(exc_info.value) == "split requires a value-taking option"


def test_split_validation_checks_type_before_multiple():
    with pytest.raises(TypeError) as exc_info:
        click.Option(["--tag"], multiple=False, is_flag=True, split=1)

    assert str(exc_info.value) == "split must be a string"
