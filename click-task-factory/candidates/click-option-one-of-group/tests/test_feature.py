import inspect

import click
from click.testing import CliRunner
import pytest


def test_option_signature_exposes_one_of_with_none_default():
    parameter = inspect.signature(click.Option.__init__).parameters["one_of"]

    assert parameter.default is None


def test_one_of_rejects_invalid_group_names_with_exact_message():
    for value in ("", 1, [], object()):
        with pytest.raises(
            TypeError, match=r"^one_of must be a non-empty string or None$"
        ):
            click.Option(["--value"], one_of=value)


def test_provided_command_line_option_satisfies_group():
    def callback(user, token):
        click.echo(user or token)

    command = click.Command(
        "cli",
        params=[
            click.Option(["--user"], one_of="identity"),
            click.Option(["--token"], one_of="identity"),
        ],
        callback=callback,
    )

    result = CliRunner().invoke(command, ["--user", "alice"])

    assert result.exit_code == 0
    assert result.output == "alice\n"


def test_declared_default_and_default_map_do_not_satisfy_group():
    def callback(user, token):
        pass

    command_with_default = click.Command(
        "cli",
        params=[
            click.Option(["--user"], default="alice", one_of="identity"),
            click.Option(["--token"], one_of="identity"),
        ],
        callback=callback,
    )
    command_with_default_map = click.Command(
        "cli",
        params=[
            click.Option(["--user"], one_of="identity"),
            click.Option(["--token"], one_of="identity"),
        ],
        callback=callback,
    )

    expected = (
        "Usage: cli [OPTIONS]\n"
        "Try 'cli --help' for help.\n"
        "\n"
        "Error: Missing option: one of --user, --token is required.\n"
    )

    default_result = CliRunner().invoke(command_with_default, [])
    default_map_result = CliRunner().invoke(
        command_with_default_map, [], default_map={"user": "alice"}
    )

    assert default_result.exit_code == 2
    assert default_result.output == expected
    assert default_map_result.exit_code == 2
    assert default_map_result.output == expected


def test_environment_variable_satisfies_group():
    command = click.Command(
        "cli",
        params=[
            click.Option(["--user"], envvar="APP_USER", one_of="identity"),
            click.Option(["--token"], one_of="identity"),
        ],
        callback=lambda user, token: click.echo(user or token),
    )

    result = CliRunner().invoke(command, [], env={"APP_USER": "alice"})

    assert result.exit_code == 0
    assert result.output == "alice\n"


def test_explicit_empty_string_satisfies_group():
    command = click.Command(
        "cli",
        params=[
            click.Option(["--user"], one_of="identity"),
            click.Option(["--token"], one_of="identity"),
        ],
        callback=lambda user, token: click.echo(
            "empty" if user == "" else "not empty"
        ),
    )

    result = CliRunner().invoke(command, ["--user", ""])

    assert result.exit_code == 0
    assert result.output == "empty\n"


def test_prompted_option_satisfies_group():
    command = click.Command(
        "cli",
        params=[
            click.Option(["--user"], prompt=True, one_of="identity"),
            click.Option(["--token"], one_of="identity"),
        ],
        callback=lambda user, token: click.echo(user or token),
    )

    result = CliRunner().invoke(command, [], input="alice\n")

    assert result.exit_code == 0
    assert result.output.endswith("alice\n")


def test_non_adjacent_group_members_are_listed_in_declaration_order():
    command = click.Command(
        "cli",
        params=[
            click.Option(["--first"], one_of="identity"),
            click.Option(["--middle"]),
            click.Option(["--last"], one_of="identity"),
        ],
        callback=lambda first, middle, last: None,
    )

    result = CliRunner().invoke(command, [])

    assert result.exit_code == 2
    assert result.output == (
        "Usage: cli [OPTIONS]\n"
        "Try 'cli --help' for help.\n"
        "\n"
        "Error: Missing option: one of --first, --last is required.\n"
    )


def test_hidden_option_with_expose_value_false_is_still_checked():
    command = click.Command(
        "cli",
        params=[
            click.Option(
                ["--secret"],
                hidden=True,
                expose_value=False,
                one_of="identity",
            ),
            click.Option(["--token"], one_of="identity"),
        ],
        callback=lambda token: click.echo("accepted"),
    )

    result = CliRunner().invoke(command, ["--secret", "value"])

    assert result.exit_code == 0
    assert result.output == "accepted\n"


def test_single_member_group_is_required():
    command = click.Command(
        "cli",
        params=[click.Option(["--user"], one_of="identity")],
        callback=lambda user: None,
    )

    result = CliRunner().invoke(command, [])

    assert result.exit_code == 2
    assert result.output.endswith(
        "Error: Missing option: one of --user is required.\n"
    )


def test_one_of_does_not_change_help_output():
    def callback(user, token):
        pass

    command_with_groups = click.Command(
        "cli",
        params=[
            click.Option(["--user"], one_of="identity"),
            click.Option(["--token"], one_of="identity"),
        ],
        callback=callback,
    )
    command_without_groups = click.Command(
        "cli",
        params=[
            click.Option(["--user"]),
            click.Option(["--token"]),
        ],
        callback=callback,
    )

    grouped_help = CliRunner().invoke(command_with_groups, ["--help"])
    ordinary_help = CliRunner().invoke(command_without_groups, ["--help"])

    assert grouped_help.exit_code == 0
    assert ordinary_help.exit_code == 0
    assert grouped_help.output == ordinary_help.output
