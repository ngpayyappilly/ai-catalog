# AI catalog

One place to find and install the organization's Copilot plugins, skills, agents, instructions and shared libraries. Git is the source of truth. The website and the Copilot marketplace file are both generated from it.

## Use it

```bash
copilot plugin marketplace add ngpayyappilly/ai-catalog
copilot plugin install sre-drafting@ai-catalog
```

To add an item, see [CONTRIBUTING.md](CONTRIBUTING.md).

## Set it up

1. `.github/CODEOWNERS` names `@ngpayyappilly`. Change it to teams if the repository moves to an organization.
2. Run `python scripts/catalog.py build`, then commit the result.
3. In Azure Pipelines, create a pipeline from `azure-pipelines.yml`. It can build a GitHub repository.
4. Protect `main`: require the pipeline. Require a code owner review once there is a second owner.
5. Turn on a dedicated secret scanner. The built-in scan catches only a few common formats.
6. Test both install commands above with a pilot user.

## Commands

| Command | Purpose |
| --- | --- |
| `python scripts/catalog.py validate` | Check every item |
| `python scripts/catalog.py build` | Write the marketplace file and `dist/` |
| `python scripts/catalog.py build --check` | Fail if the marketplace file is out of date |
| `python scripts/catalog.py stale` | Fail if an approved item is overdue for review |
| `python -m unittest discover -s tests` | Test the tool itself |

## Host the site

`dist/index.html` is one self-contained file with no outside requests. This repository is public, and the pipeline publishes the site with GitHub Pages at <https://ngpayyappilly.github.io/ai-catalog/>. Anything merged to `main` can be read by anyone.

To set it up:

1. Create a fine-grained token for this repository only, with Contents read and write and an expiry date.
2. Add it to the pipeline as a secret variable named `GH_PAGES_TOKEN`. Keep it unavailable to fork builds.
3. In the repository settings, set Pages to "Deploy from a branch", branch `gh-pages`, folder `/`.

Publishing runs on `main` only, after the tests and checks pass. `main` never holds `dist/`.

For Backstage, have a page read `dist/catalog.json`. It carries a `schema_version`, so change that number whenever a field is renamed or removed.

## Run it as a service

- **If the site is down,** installs still work, because Copilot reads the Git repository directly.
- **Starting SLOs:** 99.5% site availability, and merged items visible within 15 minutes.
- **Rollback:** revert the commit and let the pipeline rebuild.
- **Success measure:** skill use outside the team that wrote it, not the number of items.

## Move to Azure DevOps

1. Import the repository into Azure Repos.
2. Change `marketplace_source`, `source_url` and `submit_url` in `catalog.config.json`. Azure Repos source links look like `https://dev.azure.com/ORG/PROJECT/_git/REPO?path=/{path}`.
3. Point the pipeline at the new repository and add it as a build validation policy on `main`. Azure Repos ignores the `pr` block.
4. Recreate `.github/CODEOWNERS` as automatic reviewer policies.
5. Replace GitHub Pages and the publish step in `azure-pipelines.yml` with another host, such as Azure Static Web Apps.
6. Keep `.github/plugin/marketplace.json` where it is. Copilot CLI looks for it there.

**Test this before you commit to the move:** run `copilot plugin marketplace add` against an Azure Repos URL. GitHub documents support for Git repositories hosted elsewhere, but not Azure Repos by name. If it fails, keep a read-only GitHub mirror for installs.
