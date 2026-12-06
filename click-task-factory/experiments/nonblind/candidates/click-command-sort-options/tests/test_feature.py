import click
from click.testing import CliRunner


def test_sorted_options_match_documented_help_output():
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
    assert result.output == (
        "Usage: tool [OPTIONS]\n"
        "\n"
        "Options:\n"
        "  --zulu TEXT   Zulu option.\n"
        "  --alpha TEXT  Alpha option.\n"
        "  --help        Show this message and exit.\n"
    )


def test_sorting_is_case_sensitive():
    command = click.Command(
        "case",
        params=[
            click.Option(["--alpha"], help="Lowercase option."),
            click.Option(["--Zulu"], help="Uppercase option."),
        ],
        sort_options=True,
    )

    result = CliRunner().invoke(command, ["--help"])

    assert result.exit_code == 0
    assert result.output.index("--Zulu") < result.output.index("--alpha")


def test_equal_first_option_strings_keep_declaration_order():
    command = click.Command(
        "stable",
        params=[
            click.Option(
                ["--same", "--first-alias"],
                help="First record.",
            ),
            click.Option(
                ["--same", "--second-alias"],
                help="Second record.",
            ),
        ],
        sort_options=True,
    )

    with click.Context(command) as ctx:
        help_text = command.get_help(ctx)

    assert help_text.index("First record.") < help_text.index("Second record.")




def test_group_sorts_its_options_without_reordering_commands():
    group = click.Group(
        "root",
        params=[
            click.Option(["--zulu"], help="Zulu option."),
            click.Option(["--alpha"], help="Alpha option."),
        ],
        sort_options=True,
    )
    group.add_command(click.Command("zebra", callback=lambda: None))
    group.add_command(click.Command("apple", callback=lambda: None))

    result = CliRunner().invoke(group, ["--help"])

    assert result.exit_code == 0
    assert result.output.index("--alpha") < result.output.index("--help")
    assert result.output.index("--help") < result.output.index("--zulu")
    assert result.output.index("apple") < result.output.index("zebra")


