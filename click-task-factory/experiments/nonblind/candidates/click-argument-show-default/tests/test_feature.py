import click
from click.testing import CliRunner


def test_enabled_default_is_appended_to_argument_help():
    @click.command()
    @click.argument("name", default="world", show_default=True, help="Name to greet.")
    def greet(name):
        pass

    result = CliRunner().invoke(greet, ["--help"])

    assert result.exit_code == 0
    assert "[NAME]  Name to greet. [default: world]" in result.output


def test_empty_argument_help_displays_default_without_leading_space():
    @click.command()
    @click.argument("name", default="guest", show_default=True, help="")
    def greet(name):
        pass

    result = CliRunner().invoke(greet, ["--help"])

    assert result.exit_code == 0
    assert "[NAME]  [default: guest]" in result.output


def test_context_default_map_value_is_displayed():
    @click.command(context_settings={"default_map": {"name": "from-map"}})
    @click.argument("name", default="declared", show_default=True, help="Name.")
    def greet(name):
        pass

    result = CliRunner().invoke(greet, ["--help"])

    assert result.exit_code == 0
    assert "[default: from-map]" in result.output
    assert "[default: declared]" not in result.output


def test_falsey_defaults_are_displayed_as_strings():
    @click.command()
    @click.argument("zero", default=0, show_default=True, help="Zero.")
    @click.argument("false", default=False, show_default=True, help="False.")
    @click.argument("empty", default="", show_default=True, help="Empty.")
    def command(zero, false, empty):
        pass

    result = CliRunner().invoke(command, ["--help"])

    assert result.exit_code == 0
    assert "[default: 0]" in result.output
    assert "[default: False]" in result.output
    assert "[default: ]" in result.output




def test_environment_value_does_not_replace_configured_default_in_help():
    @click.command()
    @click.argument(
        "name",
        default="configured",
        envvar="NAME",
        show_default=True,
        help="Name.",
    )
    def greet(name):
        pass

    result = CliRunner().invoke(greet, ["--help"], env={"NAME": "from-env"})

    assert result.exit_code == 0
    assert "[default: configured]" in result.output
    assert "[default: from-env]" not in result.output


def test_none_default_is_not_displayed():
    @click.command()
    @click.argument("name", default=None, show_default=True, help="Name.")
    def greet(name):
        pass

    result = CliRunner().invoke(greet, ["--help"])

    assert result.exit_code == 0
    assert "Name." in result.output
    assert "[default:" not in result.output


def test_default_without_argument_help_does_not_add_arguments_section():
    @click.command()
    @click.argument("name", default="guest", show_default=True)
    def greet(name):
        pass

    result = CliRunner().invoke(greet, ["--help"])

    assert result.exit_code == 0
    assert "Arguments:" not in result.output
    assert "[default: guest]" not in result.output


def test_displaying_default_does_not_change_argument_value():
    @click.command()
    @click.argument("name", default="guest", show_default=True, help="Name.")
    def greet(name):
        click.echo(name)

    result = CliRunner().invoke(greet, [])

    assert result.exit_code == 0
    assert result.output == "guest\n"
