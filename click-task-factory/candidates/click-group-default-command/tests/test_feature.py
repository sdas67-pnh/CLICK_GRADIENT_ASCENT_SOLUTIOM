import click
from click.testing import CliRunner


def test_default_command_runs_when_no_subcommand_is_supplied():
    @click.group(default_command="run")
    def cli():
        pass

    @cli.command()
    def run():
        click.echo("running")

    result = CliRunner().invoke(cli, [])

    assert result.exit_code == 0
    assert result.output == "running\n"


def test_explicit_subcommand_takes_precedence_over_default():
    @click.group(default_command="run")
    def cli():
        pass

    @cli.command()
    def run():
        click.echo("default")

    @cli.command()
    def other():
        click.echo("explicit")

    result = CliRunner().invoke(cli, ["other"])

    assert result.exit_code == 0
    assert result.output == "explicit\n"


def test_unknown_explicit_subcommand_does_not_fall_back_to_default():
    @click.group(default_command="run")
    def cli():
        pass

    @cli.command()
    def run():
        click.echo("default")

    result = CliRunner().invoke(cli, ["missing"])

    assert result.exit_code == 2
    assert "default\n" not in result.output


def test_default_sets_invoked_subcommand_and_preserves_callback_order():
    calls = []

    @click.group(default_command="run", invoke_without_command=True)
    @click.pass_context
    def cli(ctx):
        calls.append(("group", ctx.invoked_subcommand))

    @cli.command()
    def run():
        calls.append(("command",))

    result = CliRunner().invoke(cli, [])

    assert result.exit_code == 0
    assert calls == [("group", "run"), ("command",)]


def test_unregistered_default_shows_the_no_such_command_error():
    @click.group(default_command="run")
    def cli():
        pass

    result = CliRunner().invoke(cli, [])

    assert result.exit_code == 2
    assert result.output.endswith("Error: No such command 'run'.\n")


def test_no_args_is_help_true_takes_precedence_over_default():
    @click.group(default_command="run", no_args_is_help=True)
    def cli():
        pass

    @cli.command()
    def run():
        click.echo("running")

    result = CliRunner().invoke(cli, [])

    assert result.exit_code == 0
    assert result.output.startswith("Usage:")
    assert "running\n" not in result.output


def test_help_option_displays_help_instead_of_running_default():
    @click.group(default_command="run")
    def cli():
        pass

    @cli.command()
    def run():
        click.echo("running")

    result = CliRunner().invoke(cli, ["--help"])

    assert result.exit_code == 0
    assert result.output.startswith("Usage:")
    assert "running\n" not in result.output


def test_group_options_are_parsed_before_default_dispatch():
    @click.group(default_command="run")
    @click.option("--label")
    def cli(label):
        click.echo(f"label={label}")

    @cli.command()
    def run():
        click.echo("running")

    result = CliRunner().invoke(cli, ["--label", "supplied"])

    assert result.exit_code == 0
    assert result.output == "label=supplied\nrunning\n"


def test_chained_group_uses_default_as_its_command():
    @click.group(chain=True, default_command="run")
    def cli():
        pass

    @cli.command()
    def run():
        click.echo("running")

    result = CliRunner().invoke(cli, [])

    assert result.exit_code == 0
    assert result.output == "running\n"


def test_default_command_appears_once_in_normal_command_help():
    @click.group(default_command="run")
    def cli():
        pass

    @cli.command(help="Primary action.")
    def run():
        pass

    @cli.command(help="Another action.")
    def other():
        pass

    result = CliRunner().invoke(cli, ["--help"])

    assert result.exit_code == 0
    assert result.output.count("run") == 1
    assert "other" in result.output


# Added by hand 2026-12-04 from spec rules 5, 7 and 9 (see docs/manual_fixes.md).


def test_default_overrides_invoke_without_command_no_args_is_help_default():
    # Behaviour 5: default set and no_args_is_help left as None -> acts as no_args_is_help=False,
    # regardless of invoke_without_command.
    @click.group(default_command="run", invoke_without_command=True)
    def cli():
        click.echo("group")

    @cli.command()
    def run():
        click.echo("running")

    assert cli.no_args_is_help is False
    result = CliRunner().invoke(cli, [])
    assert result.exit_code == 0
    assert result.output == "group\nrunning\n"


def test_explicit_no_args_is_help_false_selects_default():
    # Behaviour 7.
    @click.group(default_command="run", no_args_is_help=False)
    def cli():
        pass

    @cli.command()
    def run():
        click.echo("running")

    result = CliRunner().invoke(cli, [])
    assert result.exit_code == 0
    assert result.output == "running\n"


def test_default_command_none_keeps_no_args_help():
    # Behaviour 9: with default_command=None, a group with no arguments still shows help as before.
    @click.group(default_command=None)
    def cli():
        click.echo("group")

    @cli.command()
    def run():
        click.echo("running")

    assert cli.no_args_is_help is True
    result = CliRunner().invoke(cli, [])
    assert result.exit_code == 2
    assert result.output.startswith("Usage:")
    assert "group" not in result.output
    assert "running" not in result.output


def test_default_command_none_with_invoke_without_command_runs_only_group():
    # Behaviour 9: invoke_without_command keeps its existing meaning when there is no default.
    @click.group(default_command=None, invoke_without_command=True)
    def cli():
        click.echo("group")

    @cli.command()
    def run():
        click.echo("running")

    assert cli.no_args_is_help is False
    result = CliRunner().invoke(cli, [])
    assert result.exit_code == 0
    assert result.output == "group\n"


def test_default_command_none_explicit_subcommand_runs():
    # Behaviour 9: explicit subcommands are unchanged when there is no default.
    @click.group(default_command=None)
    def cli():
        click.echo("group")

    @cli.command()
    def run():
        click.echo("running")

    result = CliRunner().invoke(cli, ["run"])
    assert result.exit_code == 0
    assert result.output == "group\nrunning\n"
