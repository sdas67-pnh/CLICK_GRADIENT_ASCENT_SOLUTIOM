import click
from click.testing import CliRunner
import pytest


def test_json_public_api_identity_and_name():
    import click.types

    assert click.JSON is click.types.JSON
    assert click.JSON().name == "JSON"


def test_json_option_decodes_json_object():
    @click.command()
    @click.option("--value", type=click.JSON())
    def cli(value):
        click.echo(value["answer"])

    result = CliRunner().invoke(cli, ["--value", '{"answer": 42}'])

    assert result.exit_code == 0
    assert result.output == "42\n"


def test_json_decodes_json_value_kinds():
    @click.command()
    @click.option("--value", type=click.JSON())
    def cli(value):
        click.echo(repr(value))

    cases = [
        ("{}", "{}"),
        ("[]", "[]"),
        ('"hello"', "'hello'"),
        ("42", "42"),
        ("3.5", "3.5"),
        ("true", "True"),
        ("false", "False"),
        ("null", "None"),
    ]

    runner = CliRunner()

    for value, expected in cases:
        result = runner.invoke(cli, ["--value", value])
        assert result.exit_code == 0
        assert result.output == f"{expected}\n"


def test_json_converts_string_default():
    @click.command()
    @click.option("--value", type=click.JSON(), default='{"answer": 42}')
    def cli(value):
        click.echo(value["answer"])

    result = CliRunner().invoke(cli)

    assert result.exit_code == 0
    assert result.output == "42\n"


def test_json_leaves_already_decoded_default_unchanged():
    default = {"answer": 42}

    @click.command()
    @click.option("--value", type=click.JSON(), default=default)
    def cli(value):
        click.echo(value is default)

    result = CliRunner().invoke(cli)

    assert result.exit_code == 0
    assert result.output == "True\n"


def test_json_decodes_environment_variable_value():
    @click.command()
    @click.option("--value", type=click.JSON(), envvar="VALUE")
    def cli(value):
        click.echo(value["answer"])

    result = CliRunner().invoke(cli, env={"VALUE": '{"answer": 42}'})

    assert result.exit_code == 0
    assert result.output == "42\n"


def test_json_accepts_standard_decoder_values_and_duplicate_keys():
    @click.command()
    @click.option("--value", type=click.JSON())
    def cli(value):
        if isinstance(value, float) and value != value:
            click.echo("NaN")
        else:
            click.echo(repr(value))

    runner = CliRunner()

    result = runner.invoke(cli, ["--value", '{"answer": 1, "answer": 2}'])
    assert result.exit_code == 0
    assert result.output == "{'answer': 2}\n"

    result = runner.invoke(cli, ["--value", "NaN"])
    assert result.exit_code == 0
    assert result.output == "NaN\n"

    result = runner.invoke(cli, ["--value", "Infinity"])
    assert result.exit_code == 0
    assert result.output == "inf\n"


def test_json_option_help_uses_json_metavar():
    @click.command()
    @click.option("--value", type=click.JSON())
    def cli(value):
        pass

    result = CliRunner().invoke(cli, ["--help"])

    assert result.exit_code == 0
    assert "--value JSON" in result.output


def test_json_empty_string_error_output():
    @click.command()
    @click.option("--value", type=click.JSON())
    def cli(value):
        click.echo(value)

    result = CliRunner().invoke(cli, ["--value="])

    assert result.exit_code == 2
    assert result.output == (
        "Usage: cli [OPTIONS]\n"
        "Try 'cli --help' for help.\n"
        "\n"
        "Error: Invalid value for '--value': Invalid JSON value: ''\n"
    )


def test_json_whitespace_only_string_is_invalid():
    @click.command()
    @click.option("--value", type=click.JSON())
    def cli(value):
        click.echo(value)

    result = CliRunner().invoke(cli, ["--value", "   "])

    assert result.exit_code == 2
    assert result.output.endswith(
        "Error: Invalid value for '--value': Invalid JSON value: '   '\n"
    )
