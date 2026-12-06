import click
from click.testing import CliRunner
import pytest


def test_case_insensitive_lookup_invokes_registered_command():
    hello = click.Command("Hello", callback=lambda: click.echo("hello"))
    cli = click.Group("cli", commands=[hello], case_sensitive=False)

    result = CliRunner().invoke(cli, ["HELLO"])

    assert result.exit_code == 0
    assert result.output == "hello\n"


def test_exact_registered_name_wins_over_case_insensitive_matches():
    upper = click.Command("Foo", callback=lambda: click.echo("upper"))
    lower = click.Command("foo", callback=lambda: click.echo("lower"))
    cli = click.Group("cli", commands=[upper, lower], case_sensitive=False)

    result = CliRunner().invoke(cli, ["Foo"])

    assert result.exit_code == 0
    assert result.output == "upper\n"


def test_get_command_returns_unique_case_insensitive_match():
    command = click.Command("FoO")
    cli = click.Group("cli", commands=[command], case_sensitive=False)

    assert cli.get_command(None, "FOO") is command


def test_ambiguous_lookup_lists_matching_names_in_mapping_order():
    cli = click.Group(
        "cli",
        commands={
            "foo": click.Command("foo"),
            "Foo": click.Command("Foo"),
        },
        case_sensitive=False,
    )

    with pytest.raises(click.UsageError) as exc_info:
        cli.get_command(None, "FOO")

    assert str(exc_info.value) == "Ambiguous command 'FOO': matches foo, Foo"


def test_ambiguous_command_invocation_reports_usage_error():
    cli = click.Group(
        "cli",
        commands=[
            click.Command("Foo"),
            click.Command("foo"),
        ],
        case_sensitive=False,
    )

    result = CliRunner().invoke(cli, ["FOO"])

    assert result.exit_code == 2
    assert result.output.endswith(
        "Error: Ambiguous command 'FOO': matches Foo, foo\n"
    )


def test_get_command_returns_none_when_no_name_matches():
    cli = click.Group(
        "cli",
        commands=[click.Command("Hello")],
        case_sensitive=False,
    )

    assert cli.get_command(None, "missing") is None


def test_unknown_command_invocation_keeps_existing_error_message():
    cli = click.Group(
        "cli",
        commands=[click.Command("Hello")],
        case_sensitive=False,
    )

    result = CliRunner().invoke(cli, ["foo"])

    assert result.exit_code == 2
    assert result.output.endswith("Error: No such command 'foo'.\n")


def test_help_displays_registered_command_names():
    cli = click.Group(
        "cli",
        commands=[
            click.Command("Foo"),
            click.Command("foo"),
        ],
        case_sensitive=False,
    )

    result = CliRunner().invoke(cli, ["--help"])

    assert result.exit_code == 0
    assert "Foo" in result.output
    assert "foo" in result.output
    assert "FOO" not in result.output


def test_case_sensitive_must_be_a_bool():
    with pytest.raises(TypeError) as exc_info:
        click.Group("cli", case_sensitive=1)

    assert str(exc_info.value) == "case_sensitive must be a bool."
