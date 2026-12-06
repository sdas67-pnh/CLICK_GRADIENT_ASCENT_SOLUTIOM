import click
from click.testing import CliRunner
import pytest


def test_group_decorator_dispatches_default_command():
    @click.group(default_command="run")
    def cli():
        pass

    @cli.command()
    def run():
        click.echo("running")

    result = CliRunner().invoke(cli, [])

    assert result.exit_code == 0
    assert result.output == "running\n"


def test_group_class_dispatches_default_with_invoke_without_command():
    run = click.Command("run", callback=lambda: click.echo("running"))
    cli = click.Group(
        "cli",
        commands={"run": run},
        default_command="run",
        invoke_without_command=True,
    )

    result = CliRunner().invoke(cli, [])

    assert result.exit_code == 0
    assert result.output == "running\n"


def test_default_sets_invoked_subcommand_and_preserves_callback_order():
    @click.group(default_command="run")
    @click.pass_context
    def cli(ctx):
        click.echo(f"group:{ctx.invoked_subcommand}")

    @cli.command()
    def run():
        click.echo("command")

    result = CliRunner().invoke(cli, [])

    assert result.exit_code == 0
    assert result.output == "group:run\ncommand\n"


def test_explicit_command_and_unknown_command_do_not_fall_back_to_default():
    @click.group(default_command="run", no_args_is_help=False)
    def cli():
        pass

    @cli.command()
    def run():
        click.echo("running")

    default_result = CliRunner().invoke(cli, [])
    assert default_result.exit_code == 0
    assert default_result.output == "running\n"

    explicit_result = CliRunner().invoke(cli, ["run"])
    assert explicit_result.exit_code == 0
    assert explicit_result.output == "running\n"

    unknown_result = CliRunner().invoke(cli, ["missing"])
    assert unknown_result.exit_code == 2
    assert unknown_result.output.endswith("Error: No such command 'missing'.\n")


def test_unregistered_default_raises_no_such_command():
    @click.group(default_command="run")
    def cli():
        pass

    result = CliRunner().invoke(cli, [])

    assert result.exit_code == 2
    assert result.output.endswith("Error: No such command 'run'.\n")


def test_explicit_no_args_is_help_takes_precedence_over_default():
    @click.group(default_command="run", no_args_is_help=False)
    def dispatch_cli():
        pass

    @dispatch_cli.command()
    def run():
        click.echo("running")

    dispatch_result = CliRunner().invoke(dispatch_cli, [])
    assert dispatch_result.exit_code == 0
    assert dispatch_result.output == "running\n"

    @click.group(default_command="run", no_args_is_help=True)
    def help_cli():
        pass

    @help_cli.command()
    def run_help():
        click.echo("running")

    help_result = CliRunner().invoke(help_cli, [])

    assert help_result.exit_code == 0
    assert help_result.output.startswith("Usage:")
    assert "running\n" not in help_result.output


def test_help_option_is_parsed_before_default_dispatch():
    @click.group(default_command="run", no_args_is_help=False)
    def cli():
        pass

    @cli.command()
    def run():
        click.echo("running")

    default_result = CliRunner().invoke(cli, [])
    assert default_result.exit_code == 0
    assert default_result.output == "running\n"

    help_result = CliRunner().invoke(cli, ["--help"])

    assert help_result.exit_code == 0
    assert help_result.output.startswith("Usage:")
    assert "running\n" not in help_result.output
