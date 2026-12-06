import click
from click.testing import CliRunner


def test_sorted_options_follow_alphabetical_order():
    command = click.Command(
        "tool",
        params=[
            click.Option(["--zulu"], help="Zulu option."),
            click.Option(["--alpha"], help="Alpha option."),
        ],
        sort_options=True,
    )

    result = CliRunner().invoke(command, ["--help"])

    assert result.exit_code == 0
    assert result.output == (
        "Usage: tool [OPTIONS]\n"
        "\n"
        "Options:\n"
        "  --alpha TEXT  Alpha option.\n"
        "  --help        Show this message and exit.\n"
        "  --zulu TEXT   Zulu option.\n"
    )


def test_sort_options_false_preserves_declaration_order():
    command = click.Command(
        "tool",
        params=[
            click.Option(["--zulu"], help="Zulu option."),
            click.Option(["--alpha"], help="Alpha option."),
        ],
        sort_options=False,
    )

    result = CliRunner().invoke(command, ["--help"])

    assert result.exit_code == 0
    assert result.output.index("--zulu TEXT") < result.output.index("--alpha TEXT")


def test_sorted_options_use_case_sensitive_order():
    command = click.Command(
        "tool",
        params=[
            click.Option(["--z"], help="Lower z option."),
            click.Option(["--a"], help="Lower a option."),
            click.Option(["--A"], help="Upper A option."),
        ],
        sort_options=True,
    )

    result = CliRunner().invoke(command, ["--help"])

    assert result.exit_code == 0
    assert result.output.index("--A TEXT") < result.output.index("--a TEXT")
    assert result.output.index("--a TEXT") < result.output.index("--z TEXT")


def test_automatic_help_option_participates_in_sorting():
    command = click.Command(
        "tool",
        params=[
            click.Option(["--zulu"], help="Zulu option."),
            click.Option(["--aardvark"], help="Aardvark option."),
        ],
        sort_options=True,
    )

    result = CliRunner().invoke(command, ["--help"])

    assert result.exit_code == 0
    assert result.output.index("--aardvark TEXT") < result.output.index("--help")
    assert result.output.index("--help") < result.output.index("--zulu TEXT")


def test_hidden_option_is_omitted_from_sorted_help_records():
    command = click.Command(
        "tool",
        params=[
            click.Option(["--middle"], help="Hidden option.", hidden=True),
            click.Option(["--zulu"], help="Zulu option."),
            click.Option(["--alpha"], help="Alpha option."),
        ],
        sort_options=True,
    )

    result = CliRunner().invoke(command, ["--help"])

    assert result.exit_code == 0
    assert "--middle" not in result.output
    assert result.output.index("--alpha TEXT") < result.output.index("--zulu TEXT")


def test_group_sorts_its_options_without_reordering_commands():
    group = click.Group(
        name="tool",
        commands=[
            click.Command("zulu", help="Zulu command."),
            click.Command("alpha", help="Alpha command."),
        ],
        params=[
            click.Option(["--zulu"], help="Zulu option."),
            click.Option(["--alpha"], help="Alpha option."),
        ],
        sort_options=True,
    )

    result = CliRunner().invoke(group, ["--help"])

    assert result.exit_code == 0
    assert result.output.index("--alpha TEXT") < result.output.index("--zulu TEXT")
    assert result.output.index("  alpha") < result.output.index("  zulu")


