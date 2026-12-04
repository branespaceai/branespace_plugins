# Branespace plugins

[![Plugin catalog CI](https://github.com/branespaceai/branespace_plugins/actions/workflows/catalog.yml/badge.svg?branch=main)](https://github.com/branespaceai/branespace_plugins/actions/workflows/catalog.yml)
[![Plugin SDK documentation](https://img.shields.io/badge/Plugin_SDK-Documentation-246782)](https://docs.branespace.ai/sdk-today)
[![License AGPL-3.0-only](https://img.shields.io/badge/License-AGPL--3.0--only-61368c)](LICENSE)

These are the official plugin sources for Branespace. Any part of your software can be delivered as a plugin. Once installed and activated, it is part of the larger system and connected to the AI stack, on a personal computer or in a team deployment. A plugin can connect an agent to a model, give it a tool or skill, or add an application to the Web Shell. For example, a conversation can show an interactive CRM chart and a 3D scene side by side. Each plugin declares its capabilities in its own `plugin.json`.

[Browse plugin releases](https://registry.branespace.ai/plugins)

## Explore the catalog

| Plugin | What you can do |
| --- | --- |
| [Simple CRM](crm.simple/README.md) | Manage contacts, accounts and opportunities. Ask about CRM records in a conversation and explore the results in a chart or table. |
| [Shumbark Studio 3D](shumbark/README.md) | Open a 3D scene, ask for changes and inspect the proposed edit in the studio. |
| [Cutroom Studio](cutroom/README.md) | Edit video on a timeline. Preview a requested cut or fade before applying it. |
| [Local Vector Memory](memory/README.md) | Retain selected facts and recall them in later conversations. |
| [Ollama](provider.ollama/README.md) and [OpenAI](provider.openai/README.md) | Connect a profile to a model for inference or embeddings. |
| [GitHub skill](skill.github/README.md) | Inspect issues, pull requests and workflow runs using the GitHub CLI and your own account. |

## Inspect a source checkout

Install the CLI from [Branespace Core](https://github.com/branespaceai/branespace), initialize a personal home, and set `BRANESPACE_DEMO_HOME` to its path. From the directory containing your `branespace` checkout, run the following commands.

```sh
git clone https://github.com/branespaceai/branespace_plugins.git
branespace plugins list \
  --home "$BRANESPACE_DEMO_HOME" \
  --plugin-source-root ./branespace/plugins \
  --plugin-source-root ./branespace_plugins \
  --plugin-source-root ./branespace_plugins/agentic_computer_resource_local/plugins
```

The three roots contain Core's bundled contracts, this catalog, and the individual platform-specific computer providers. Listing them reads the manifests and reports lifecycle state. To use a plugin in the Shell, start Core with the same source roots, then open **System → Settings → Plugins** to install, enable and activate it. Choose the provider or tool in your profile where applicable. Each plugin's README describes its prerequisites, including any models, accounts or native tools you need.

## Author a plugin

Start with [Plugin anatomy](https://docs.branespace.ai/plugin-anatomy) for a minimal source tree and manifest. The [Plugin SDK reference](https://docs.branespace.ai/sdk-today) explains which contracts a plugin can declare and which versioned interfaces it can import. For a working example, compare the [Simple CRM manifest](crm.simple/plugin.json) with its [app source](crm.simple/ui/).

## Releases and source history

Plugins are independently versioned. Identify a release by its immutable repository commit **and plugin subpath**, together with the exact manifest, declared artifacts and required compatibility evidence. Check each plugin's README and applicable `AGENTS.md` for its tested scope. Core’s release tooling verifies the repository commit and the plugin subtree together.

The source import preserved commits and authors without squashing. The original branch heads are ancestors of `main`. Local `archive/<folder>/<original-branch>` refs and private backups preserve the original branch names. The three historical tags under `archive/<folder>/` retain their original meaning. The import produced no new compatibility lock or release evidence.

The project owner approved an exception to the 15-entry directory limit on 2026-11-10. The catalog root may grow without a fixed plugin count. Individual plugins retain their internal structure rules.

## License

Original first-party code is licensed under **AGPL-3.0-only**, including nested platform providers and folders that previously had no license file, under the project owner's 2026-10-13 decision. Existing component notices and third-party licenses remain in force. Distributable packages must include the applicable license texts and notices. [Full license](LICENSE)
