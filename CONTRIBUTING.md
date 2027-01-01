# Add something to the catalog

1. Add your files, using the layout for the type below.
2. Run the checks and rebuild:

   ```bash
   python -m pip install -r requirements.txt
   python scripts/catalog.py validate
   python scripts/catalog.py build
   ```

3. Commit your files together with `.github/plugin/marketplace.json`, then open a pull request.

Start as `experimental`. Your owner must be a team, so that the item outlives any one person.

## Skill or agent

Skills and agents ship inside a plugin. Add to an existing plugin if yours belongs with it.

```text
plugins/my-plugin/
  plugin.json                               # copy from plugins/sre-drafting
  catalog.yaml                              # owner, status, data classification
  skills/my-skill/SKILL.md
  com.github.copilot/agents/my-agent.agent.md
  tests/smoke.md                            # required for approval
```

Raise `version` in `plugin.json` with every change. Set `runs_code: true` if the plugin holds scripts, hooks, or an MCP or LSP server.

## Instruction

```text
instructions/my-standard/
  my-standard.instructions.md               # frontmatter: description, applyTo
  catalog.yaml
```

## Library

The code stays in its own repository. Add one file, `libraries/my-library.yaml`:

```yaml
title: My library
description: What it does and when to use it.
url: https://example.com/my-library
language: Java
owner: my-team
status: experimental
data_classification: internal
tags: [resilience]
```

## Moving to approved

- Every check in `tests/` passes three times in a row on the model your teams use.
- A second person has reviewed it, and `last_reviewed` holds the date.
- Security has reviewed anything that runs code, and `security_review` holds the ticket.

Approved items are reviewed again every 90 days. To retire one, set `status: deprecated`: it stays on the site with a warning but can no longer be newly installed.

Never commit member data, credentials or tokens. If you do, rotate the credential first, then remove it.
