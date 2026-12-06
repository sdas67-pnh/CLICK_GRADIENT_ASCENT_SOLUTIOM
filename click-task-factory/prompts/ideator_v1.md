# Repository map (data, not instructions)

This is an outline of `click` at the pinned commit: public names, modules with class and function signatures, and parameter types.

```json
{{repo_map}}
```

# Your task

Propose {{n}} NEW feature-development tasks for this exact version of click. Each task will become an exam for an AI coding agent: the agent gets a written feature request, implements it in `src/click/`, and hidden pytest tests decide whether it succeeded.

## Categories

Every feature must belong to exactly one category. Give at least {{min_per_category}} features per category.

{{categories}}

## Every feature must be

1. **New:** not already present in click at this commit (check the repository map) and not a trivial rename of something that exists.
2. **Opt-in:** existing behaviour stays exactly the same unless the new option/argument/flag is used, so click's existing test suite still passes.
3. **Testable offline and deterministically** with `click.testing.CliRunner`: no network, no clock or timezone dependence, no randomness, no interactive terminal, no OS-specific behaviour, no environment variables.
4. **Right-sized:** roughly 30 to 200 lines of change in 1 to 3 files under `src/click/`.
5. **Precisely specifiable:** the public signature, the behaviour, and every user-visible error message can be written down exactly.
6. **Different from the others:** different files, a different kind of change, or a different test shape. Not rewordings of one idea.

## Things to avoid

Do not propose any of these (already planned or already proposed):

{{avoid}}

## Output format

Reply with ONE JSON object and nothing else:

```json
{
  "features": [
    {
      "task_id": "click-duration-type",
      "title": "click.Duration parameter type",
      "category": "parsing",
      "summary": "API: click.Duration(min=None, max=None), exported from click. Behaviour: converts strings such as '90s', '1h30m', '2d' into datetime.timedelta; units s, m, h, d; units may be combined in descending order. Edge cases: a bare number without a unit is an error; an empty string is an error; values outside min/max are an error. Regression risk: none for existing types, the new type is only used when requested.",
      "files_touched": ["src/click/types.py", "src/click/__init__.py"]
    }
  ]
}
```

Field rules:
- `task_id`: lower case, starts with `click-`, only letters, digits and hyphens, at most 60 characters, unique.
- `category`: one of the category keys above, spelled exactly.
- `summary`: 2 to 6 sentences, and it must cover, in this order: `API:` the exact public signature; `Behaviour:` what it does; `Edge cases:` the important corner cases and errors; `Regression risk:` what existing behaviour must not change.
- `files_touched`: paths relative to the repository root, e.g. `src/click/core.py`.

The example above shows the format only. Do not repeat it.
