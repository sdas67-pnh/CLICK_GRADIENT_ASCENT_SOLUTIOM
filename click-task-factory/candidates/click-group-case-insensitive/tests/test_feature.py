import inspect

import click
import pytest
from click.testing import CliRunner


def test_group_case_sensitive_defaults_to_true():
    parameter = inspect.signature(click.Group).parameters["case_sensitive"]

    assert parameter.default is True


def test_case_insensitive_lookup_dispatches_unique_mixed_case_name():
    command = click.Command("Hello", callback=lambda: click.echo("hello"))
    cli = click.Group("cli", commands=[command], case_sensitive=False)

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


def test_ambiguous_case_insensitive_lookup_reports_names_in_registration_order():
    commands = [
        click.Command("Foo", callback=lambda: None),
        click.Command("foo", callback=lambda: None),
    ]
    cli = click.Group("cli", commands=commands, case_sensitive=False)

    result = CliRunner().invoke(cli, ["FOO"])

    assert result.exit_code == 2
    assert result.output.endswith(
        "Error: Ambiguous command 'FOO': matches Foo, foo\n"
    )


def test_unknown_name_keeps_existing_no_such_command_error():
    command = click.Command("Hello", callback=lambda: None)
    cli = click.Group("cli", commands=[command], case_sensitive=False)

    result = CliRunner().invoke(cli, ["foo"])

    assert result.exit_code == 2
    assert result.output.endswith("Error: No such command 'foo'.\n")


def test_case_sensitive_true_requires_exact_registered_name():
    command = click.Command("Hello", callback=lambda: click.echo("hello"))
    cli = click.Group("cli", commands=[command], case_sensitive=True)
    runner = CliRunner()

    exact_result = runner.invoke(cli, ["Hello"])
    different_case_result = runner.invoke(cli, ["HELLO"])

    assert exact_result.exit_code == 0
    assert exact_result.output == "hello\n"
    assert different_case_result.exit_code == 2
    assert different_case_result.output.endswith("Error: No such command 'HELLO'.\n")


def test_case_sensitive_must_be_a_bool():
    with pytest.raises(TypeError) as exc_info:
        click.Group("cli", case_sensitive=1)

    assert str(exc_info.value) == "case_sensitive must be a bool."


def test_help_displays_registered_command_names_unchanged():
    commands = [
        click.Command("Foo", callback=lambda: None),
        click.Command("foo", callback=lambda: None),
    ]
    cli = click.Group("cli", commands=commands, case_sensitive=False)

    result = CliRunner().invoke(cli, ["--help"])

    assert result.exit_code == 0
    assert "Foo" in result.output
    assert "foo" in result.output
