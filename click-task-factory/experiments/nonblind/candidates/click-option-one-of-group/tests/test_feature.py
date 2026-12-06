import click
from click.testing import CliRunner
import pytest


def _identity_command(*, user_default=None):
    params = [
        click.Option(["--user"], default=user_default, one_of="identity"),
        click.Option(["--token"], one_of="identity"),
    ]

    def callback(user, token):
        click.echo(user or token or "")

    return click.Command("cli", params=params, callback=callback)


@pytest.mark.parametrize("value", ["", 42])
def test_invalid_one_of_value_raises_exact_type_error(value):
    with pytest.raises(
        TypeError, match=r"^one_of must be a non-empty string or None$"
    ):
        click.Option(["--user"], one_of=value)


def test_missing_group_member_reports_exact_usage_error():
    result = CliRunner().invoke(_identity_command(), [])

    assert result.exit_code == 2
    assert result.output == (
        "Usage: cli [OPTIONS]\n"
        "Try 'cli --help' for help.\n"
        "\n"
        "Error: Missing option: one of --user, --token is required.\n"
    )


def test_command_line_option_satisfies_group():
    result = CliRunner().invoke(_identity_command(), ["--token", "secret"])

    assert result.exit_code == 0
    assert result.output == "secret\n"


def test_declared_default_does_not_satisfy_group():
    result = CliRunner().invoke(_identity_command(user_default="alice"), [])

    assert result.exit_code == 2
    assert result.output.endswith(
        "Error: Missing option: one of --user, --token is required.\n"
    )


def test_default_map_value_does_not_satisfy_group():
    result = CliRunner().invoke(
        _identity_command(), [], default_map={"user": "alice"}
    )

    assert result.exit_code == 2
    assert result.output.endswith(
        "Error: Missing option: one of --user, --token is required.\n"
    )


def test_environment_variable_satisfies_group():
    result = CliRunner().invoke(
        click.Command(
            "cli",
            params=[
                click.Option(
                    ["--user"], envvar="APP_USER", one_of="identity"
                ),
                click.Option(["--token"], one_of="identity"),
            ],
            callback=lambda user, token: click.echo(user or token or ""),
        ),
        [],
        env={"APP_USER": "alice"},
    )

    assert result.exit_code == 0
    assert result.output == "alice\n"


def test_explicit_empty_string_satisfies_group():
    result = CliRunner().invoke(_identity_command(), ["--user", ""])

    assert result.exit_code == 0
    assert result.output == "\n"


def test_nonadjacent_group_members_are_checked_in_first_declaration_order():
    command = click.Command(
        "cli",
        params=[
            click.Option(["--first"], one_of="later"),
            click.Option(["--middle"], one_of="earlier"),
            click.Option(["--last"], one_of="later"),
        ],
        callback=lambda first, middle, last: None,
    )

    result = CliRunner().invoke(command, [])

    assert result.exit_code == 2
    assert result.output.endswith(
        "Error: Missing option: one of --first, --last is required.\n"
    )


def test_group_names_are_case_sensitive():
    command = click.Command(
        "cli",
        params=[
            click.Option(["--user"], one_of="identity"),
            click.Option(["--token"], one_of="Identity"),
        ],
        callback=lambda user, token: None,
    )

    result = CliRunner().invoke(command, ["--user", "alice"])

    assert result.exit_code == 2
    assert result.output.endswith(
        "Error: Missing option: one of --token is required.\n"
    )


def test_help_exits_without_enforcing_group_requirement():
    result = CliRunner().invoke(_identity_command(), ["--help"])

    assert result.exit_code == 0
    assert result.output.startswith("Usage: cli [OPTIONS]\n")
    assert "--user TEXT" in result.output
    assert "--token TEXT" in result.output
    assert "Error:" not in result.output
