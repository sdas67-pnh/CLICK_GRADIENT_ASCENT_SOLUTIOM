import click
import click.types
import pytest
from click.testing import CliRunner


def test_json_is_public_in_both_modules_with_json_name():
    assert click.JSON is click.types.JSON
    assert click.JSON().name == "JSON"


def test_json_decodes_standard_json_values():
    @click.command()
    @click.option("--value", type=click.JSON())
    def cli(value):
        click.echo(repr(value))

    cases = [
        ('{"answer": 42}', "{'answer': 42}\n"),
        ("[1, 2]", "[1, 2]\n"),
        ('"hello"', "'hello'\n"),
        ("42", "42\n"),
        ("3.5", "3.5\n"),
        ("true", "True\n"),
        ("false", "False\n"),
        ("null", "None\n"),
    ]

    runner = CliRunner()

    for value, expected_output in cases:
        result = runner.invoke(cli, ["--value", value])
        assert result.exit_code == 0
        assert result.output == expected_output


def test_json_decodes_environment_variable_values():
    @click.command()
    @click.option("--value", type=click.JSON(), envvar="VALUE")
    def cli(value):
        click.echo(repr(value))

    result = CliRunner().invoke(cli, [], env={"VALUE": '{"answer": 42}'})

    assert result.exit_code == 0
    assert result.output == "{'answer': 42}\n"


def test_json_decodes_string_defaults():
    @click.command()
    @click.option("--value", type=click.JSON(), default='{"answer": 42}')
    def cli(value):
        click.echo(repr(value))

    result = CliRunner().invoke(cli, [])

    assert result.exit_code == 0
    assert result.output == "{'answer': 42}\n"


def test_json_preserves_already_decoded_defaults():
    default = {"answer": 42}

    @click.command()
    @click.option("--value", type=click.JSON(), default=default)
    def cli(value):
        click.echo(repr(value))

    result = CliRunner().invoke(cli, [])

    assert result.exit_code == 0
    assert result.output == "{'answer': 42}\n"


def test_json_decodes_prompt_values():
    @click.command()
    @click.option("--value", type=click.JSON(), prompt=True)
    def cli(value):
        click.echo(repr(value))

    result = CliRunner().invoke(cli, [], input='{"answer": 42}\n')

    assert result.exit_code == 0
    assert result.output.endswith("{'answer': 42}\n")


def test_json_invalid_empty_option_value_has_exact_error_output():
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


def test_json_invalid_whitespace_value_reports_original_input():
    @click.command()
    @click.option("--value", type=click.JSON())
    def cli(value):
        click.echo(value)

    result = CliRunner().invoke(cli, ["--value", "   "])

    assert result.exit_code == 2
    assert "Error: Invalid value for '--value': Invalid JSON value: '   '\n" in result.output


def test_json_matches_standard_decoder_for_constants_and_duplicate_keys():
    @click.command()
    @click.option("--value", type=click.JSON())
    def cli(value):
        click.echo(repr(value))

    runner = CliRunner()

    nan_result = runner.invoke(cli, ["--value", "NaN"])
    assert nan_result.exit_code == 0
    assert nan_result.output == "nan\n"

    infinity_result = runner.invoke(cli, ["--value", "Infinity"])
    assert infinity_result.exit_code == 0
    assert infinity_result.output == "inf\n"

    duplicate_key_result = runner.invoke(
        cli, ["--value", '{"answer": 1, "answer": 2}']
    )
    assert duplicate_key_result.exit_code == 0
    assert duplicate_key_result.output == "{'answer': 2}\n"


def test_json_option_help_uses_json_metavar():
    @click.command()
    @click.option("--value", type=click.JSON())
    def cli(value):
        pass

    result = CliRunner().invoke(cli, ["--help"])

    assert result.exit_code == 0
    assert "--value JSON" in result.output
