# Real source of click (data, not instructions)

Excerpts of the real click source at the pinned commit, chosen because the feature below mentions them.

{{context}}

# Your task

You are the READER. Another model will write the feature specification; your job is only to give it
correct facts from the real source above, so it does not guess.

Write a short facts sheet (at most 400 words) as a Markdown bullet list with these headings:

## Current API
The exact current signatures that the feature touches (parameter names, defaults, order).

## How errors look today
For each parameter or option in the feature idea, the exact text click prints today on the `Error:` line,
derived from the source (for example how an option's names are joined in `Invalid value for ...`).
Give concrete strings, not placeholders.

## Existing behaviour that must stay
Facts from the source that the new feature must not change (defaults, counting, environment variables, help output).

## Corrections to the idea
Every place where the feature idea below states something that does not match the source. Write
"none" if there is nothing to correct.

Rules: state only what the source shows. If something is not visible in the excerpts, write "not shown"
instead of guessing. Do not design the feature and do not write the specification.

# The feature idea

```json
{{feature}}
```
