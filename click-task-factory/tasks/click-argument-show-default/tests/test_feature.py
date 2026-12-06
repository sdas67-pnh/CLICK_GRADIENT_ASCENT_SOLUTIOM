import click
from click.testing import CliRunner
import pytest


def test_argument_help_shows_configured_default():
    @click.command()
    @click.argument(
        "name",
        default="world",
        show_default=True,
        help="Name to greet.",
    )
    def greet(name):
        click.echo(f"Hello, {name}!")

    result = CliRunner().invoke(greet, ["--help"])

    assert result.exit_code == 0
    assert "[NAME]  Name to greet. [default: world]" in result.output


def test_empty_argument_help_shows_default_without_leading_space():
    @click.command()
    @click.argument("name", default="guest", show_default=True, help="")
    def greet(name):
        click.echo(name)

    result = CliRunner().invoke(greet, ["--help"])

    assert result.exit_code == 0
    assert "[NAME]  [default: guest]" in result.output


def test_callable_default_is_evaluated_again_for_a_later_help_request():
    calls = []

    def default_name():
        calls.append(len(calls) + 1)
        return "guest"

    @click.command()
    @click.argument("name", default=default_name, show_default=True, help="Name.")
    def greet(name):
        click.echo(name)

    runner = CliRunner()
    first = runner.invoke(greet, ["--help"])
    calls_after_first_help = len(calls)
    second = runner.invoke(greet, ["--help"])

    assert first.exit_code == 0
    assert "[default: guest]" in first.output
    assert second.exit_code == 0
    assert "[default: guest]" in second.output
    assert calls_after_first_help > 0
    assert len(calls) > calls_after_first_help


def test_context_default_map_value_is_shown():
    @click.command()
    @click.argument("name", default="declared", show_default=True, help="Name.")
    def greet(name):
        click.echo(name)

    result = CliRunner().invoke(
        greet,
        ["--help"],
        default_map={"name": "from map"},
    )

    assert result.exit_code == 0
    assert "[default: from map]" in result.output
    assert "[default: declared]" not in result.output


@pytest.mark.parametrize(
    ("default", "expected"),
    [
        (0, "[default: 0]"),
        (False, "[default: False]"),
        ("", "[default: ]"),
    ],
)
def test_non_none_falsy_defaults_are_shown(default, expected):
    @click.command()
    @click.argument("value", default=default, show_default=True, help="Value.")
    def command(value):
        click.echo(value)

    result = CliRunner().invoke(command, ["--help"])

    assert result.exit_code == 0
    assert expected in result.output


@pytest.mark.parametrize("default", [None, pytest.param("not supplied", id="no-default")])
def test_none_or_absent_default_is_not_shown(default):
    @click.command()
    @click.argument(
        "value",
        **({"default": default} if default != "not supplied" else {}),
        required=False,
        show_default=True,
        help="Value.",
    )
    def command(value):
        click.echo(value)

    result = CliRunner().invoke(command, ["--help"])

    assert result.exit_code == 0
    assert "[default:" not in result.output


def test_invocation_values_do_not_replace_configured_default_in_help():
    @click.command()
    @click.argument(
        "name",
        default="configured",
        envvar="NAME",
        show_default=True,
        help="Name.",
    )
    def greet(name):
        click.echo(name)

    runner = CliRunner()
    env_result = runner.invoke(greet, ["--help"], env={"NAME": "from-env"})
    cli_result = runner.invoke(
        greet,
        ["from-cli", "--help"],
        env={"NAME": "from-env"},
    )

    assert env_result.exit_code == 0
    assert "[default: configured]" in env_result.output
    assert "from-env" not in env_result.output
    assert cli_result.exit_code == 0
    assert "[default: configured]" in cli_result.output
    assert "from-cli" not in cli_result.output


def test_default_alone_does_not_add_argument_help_section():
    @click.command()
    @click.argument("name", default="world", show_default=True)
    def greet(name):
        click.echo(name)

    result = CliRunner().invoke(greet, ["--help"])

    assert result.exit_code == 0
    assert "Arguments:" not in result.output
    assert "[default:" not in result.output


def test_showing_default_does_not_change_argument_conversion():
    @click.command()
    @click.argument("count", type=click.INT, default=3, show_default=True, help="Count.")
    def command(count):
        click.echo(f"{count}:{type(count).__name__}")

    help_result = CliRunner().invoke(command, ["--help"])
    invoke_result = CliRunner().invoke(command, ["4"])

    assert help_result.exit_code == 0
    assert "[default: 3]" in help_result.output
    assert invoke_result.exit_code == 0
    assert invoke_result.output == "4:int\n"
