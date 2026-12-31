<p align="center">
  <a href="https://branespace.ai/">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset=".github/readme/logo-dark.svg">
      <source media="(prefers-color-scheme: light)" srcset=".github/readme/logo-light.svg">
      <img src=".github/readme/logo-any.svg" alt="branespace.ai" width="260">
    </picture>
  </a>
</p>

<h1 align="center">Everything is a plugin</h1>

<p align="center">
  Apps, models, integrations, channels, skills and the agent harness itself,<br>
  for Branespace, the open-source AI&nbsp;workspace.
</p>

<p align="center">
  <a href="https://registry.branespace.ai/plugins"><strong>Browse the Registry</strong></a> ·
  <a href="#all-plugins">All&nbsp;plugins</a> ·
  <a href="#build-your-own">Build&nbsp;your&nbsp;own</a> ·
  <a href="https://github.com/branespaceai/branespace#readme">Get&nbsp;Branespace</a>
</p>

<p align="center">
  <a href="https://registry.branespace.ai/plugins"><img src="https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fregistry.branespace.ai%2Fapi%2Fregistry%2Fv1%2Fplugins&query=%24.total&label=plugins&labelColor=1c2340&color=6c57eb" alt="Plugins in the Registry"></a>
  <a href="https://github.com/branespaceai/branespace_plugins/actions/workflows/catalog.yml"><img src="https://img.shields.io/github/actions/workflow/status/branespaceai/branespace_plugins/catalog.yml?branch=main&label=CI&labelColor=1c2340&color=4a5578" alt="CI status"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-AGPL--3.0--only-4a5578?labelColor=1c2340" alt="License: AGPL-3.0-only"></a>
</p>

<p align="center">
  <a href="#all-plugins">
    <picture>
      <source media="(max-width: 1099px)" srcset=".github/readme/wall-phone.svg" width="480">
      <source media="(prefers-color-scheme: dark)" srcset=".github/readme/wall-dark.svg">
      <source media="(prefers-color-scheme: light)" srcset=".github/readme/wall-light.svg">
      <img src=".github/readme/wall-phone.svg" width="100%" alt="All 107 plugins in the Registry, in eight groups: 4 apps, 21 models, 12 integrations, 12 channels, 37 skills, 7 search, 10 agent stack, 4 devices. The same list follows as text under All plugins.">
    </picture>
  </a>
</p>

## Start with an app

An agent can use several plugins in one conversation. Here it checks the stock in Simple ERP, then shows the part in 3D with Shumbark Studio 3D.

<p align="center">
  <a href="https://branespace.ai/showcases#showcase-erp-3d">
    <picture>
      <source media="(prefers-reduced-motion: reduce) and (max-width: 900px)" srcset=".github/readme/showcase-phone-still.webp">
      <source media="(prefers-reduced-motion: reduce)" srcset=".github/readme/showcase-still.webp">
      <source media="(max-width: 900px)" srcset=".github/readme/showcase-phone.webp">
      <img src=".github/readme/showcase.webp" alt="Someone asks whether part 121EG01Y02 is in stock, and the result from Simple ERP opens as a table: 48 available in one warehouse. They ask to see it in 3D, and a 3D model of the part appears and is turned around. At the end, the 3D model and the ERP results are next to each other in one workspace." width="838">
    </picture>
  </a>
  <br>
  <sub>Cut from the <a href="https://branespace.ai/showcases#showcase-erp-3d">ERP and 3D showcase</a>, without the waits. Demo data. Approvals aren't shown, and the messages are lightly edited. The part is an illustration made from its ERP&nbsp;description.</sub>
</p>

<p align="center">
  <a href="erp.simple/README.md"><picture><source media="(prefers-reduced-motion: reduce) and (min-width: 1012px)" srcset=".github/readme/card-erp-app-still.webp" width="49%"><source media="(prefers-reduced-motion: reduce)" srcset=".github/readme/card-erp-app-still.webp"><source media="(min-width: 1012px)" srcset=".github/readme/card-erp-app.webp" width="49%"><img src=".github/readme/card-erp-app.webp" width="410" alt="Simple ERP: the item list, then the inventory tab and the form for one stock position. It also has partners, orders and invoices."></picture></a>
  <a href="crm.simple/README.md"><picture><source media="(prefers-reduced-motion: reduce) and (min-width: 1012px)" srcset=".github/readme/card-crm-app-still.webp" width="49%"><source media="(prefers-reduced-motion: reduce)" srcset=".github/readme/card-crm-app-still.webp"><source media="(min-width: 1012px)" srcset=".github/readme/card-crm-app.webp" width="49%"><img src=".github/readme/card-crm-app.webp" width="410" alt="Simple CRM: the accounts, then the opportunities and the form for a new one. It also has contacts."></picture></a>
  <a href="shumbark/README.md"><picture><source media="(prefers-reduced-motion: reduce) and (min-width: 1012px)" srcset=".github/readme/card-shumbark-app-still.webp" width="49%"><source media="(prefers-reduced-motion: reduce)" srcset=".github/readme/card-shumbark-app-still.webp"><source media="(min-width: 1012px)" srcset=".github/readme/card-shumbark-app.webp" width="49%"><img src=".github/readme/card-shumbark-app.webp" width="410" alt="Shumbark Studio 3D: someone makes a table top thicker by hand. Then a table with chairs that an agent made is turned around."></picture></a>
  <a href="cutroom/README.md"><picture><source media="(prefers-reduced-motion: reduce) and (min-width: 1012px)" srcset=".github/readme/card-cutroom-app-still.webp" width="49%"><source media="(prefers-reduced-motion: reduce)" srcset=".github/readme/card-cutroom-app-still.webp"><source media="(min-width: 1012px)" srcset=".github/readme/card-cutroom-app.webp" width="49%"><img src=".github/readme/card-cutroom-app.webp" width="410" alt="Cutroom Studio: a clip is added to the timeline and someone drags the playhead through it, then a timeline with several clips on two tracks."></picture></a>
</p>

Use the 3D studio and the video editor as they are, in a Chromium browser such as Chrome or Edge. Safari and Firefox haven't been checked yet. Simple CRM and Simple ERP are small examples to build on. The ERP keeps records but does no accounting.

## All plugins

Open a group to see what each plugin does. Most plugins that connect to a service haven't been used with a live account or on Windows yet, and the Local PDF, Obsidian and Whisper skills haven't been tried on real files. Their READMEs say what was checked.

<details>
<summary><strong>Apps</strong> · 4</summary>
<br>

Applications with their own interface. Your agent can work in them too.

| Plugin | What it does |
| :-- | :-- |
| [Cutroom Studio](cutroom/README.md) | Edit video and effects in the browser |
| [Shumbark Studio 3D](shumbark/README.md) | Model in 3D, by hand or by asking an agent, and review its changes before you apply them |
| [Simple CRM](crm.simple/README.md) | Accounts, contacts, opportunities and activities. A small example to build on. A team can try sharing the records in a Supabase database |
| [Simple ERP](erp.simple/README.md) | Partners, inventory, orders, invoices and payments, without accounting. A small example to build on. A team can try sharing the records in a Supabase database |

</details>

<details>
<summary><strong>Models</strong> · 21</summary>
<br>

Run models on your computer, or connect a cloud provider with your own account. An agent needs a model with tool support to use apps, connected services or channels. With the others, it can still run commands you approve and use skills. Web search and image generation need a provider that offers them.

**Yes** means the plugin supports tools. The model you pick has to support them too, and you can check that in the agent's profile. With **text only**, an agent can't use files and tools together, or work inside the 3D studio and the video editor.

| Plugin | What you get | Tool support |
| :-- | :-- | :-- |
| [Anthropic](provider.anthropic/README.md) | Claude models for text and images, with your own API key | Not yet |
| [AWS Bedrock](provider.bedrock/README.md) | Models in your AWS account, including image generation | Not yet |
| [Azure OpenAI](provider.azure/README.md) | Models you deployed in Azure, including image generation | Not yet |
| [Cerebras](provider.cerebras/README.md) | Open models on Cerebras, with your own API key | Yes |
| [DeepSeek](provider.deepseek/README.md) | DeepSeek's cloud models, with your own API key | Yes, text only |
| [Fireworks AI](provider.fireworks/README.md) | Open models on Fireworks AI, with your own API key | Yes |
| [Gemini](provider.gemini/README.md) | Gemini models for text and images, plus image generation and embeddings | Not yet |
| [Groq](provider.groq/README.md) | Open-weight models on Groq, with your own API key | Yes |
| [Hugging Face](provider.huggingface/README.md) | Open models through Hugging Face Inference Providers, with your own token | Yes |
| [llama.cpp](provider.llamacpp/README.md) | Models and embeddings you serve with llama-server on your computer | Yes |
| [LM Studio](provider.lmstudio/README.md) | Models and embeddings from LM Studio on your computer | Yes |
| [Mistral AI](provider.mistral/README.md) | Mistral models and embeddings, with your own API key | Yes |
| [NVIDIA NIM](provider.nvidia_nim/README.md) | Models in NVIDIA's hosted catalog, with your own API key. Without a paid subscription, for testing only and without personal or confidential data | Yes |
| [Ollama](provider.ollama/README.md) | Models and embeddings from Ollama on your computer | Yes |
| [OpenAI](provider.openai/README.md) | OpenAI models, embeddings, image generation and web search | Yes |
| [OpenRouter](provider.openrouter/README.md) | Models from many vendors, with one API key | Yes |
| [Together AI](provider.together/README.md) | Open models on Together AI, with your own API key | Yes |
| [Vertex AI](provider.vertex/README.md) | Google models in your Google Cloud project, including image generation | Not yet |
| [vLLM](provider.vllm/README.md) | Models and embeddings from a vLLM server on your computer | Not yet |
| [Workers AI](provider.cloudflare/README.md) | Models in your Cloudflare account, including image generation | Not yet |
| [xAI](provider.xai/README.md) | Grok models for text and images, plus image generation | Yes |

</details>

<details>
<summary><strong>Integrations</strong> · 12</summary>
<br>

Each one connects your agent to a service through its MCP server, and you sign in with your own account.

They don't work in the installed app yet, because they need **Core Remote Tool Catalog Caller**, which isn't in the app or the Registry. To use one, [run Branespace from source](#run-from-source). They also need **MCP Gateway** and **Connections** (listed as Core Connection Authorization) from the agent stack, and all but HubSpot and Salesforce need **MCP Connections**.

| Plugin | What it connects to |
| :-- | :-- |
| [Cloudflare](integration.cloudflare/README.md) | Cloudflare's API |
| [HubSpot](integration.hubspot/README.md) | HubSpot's official server |
| [Intercom](integration.intercom/README.md) | Intercom's US and EU servers |
| [Jira and Confluence](integration.atlassian/README.md) | Atlassian's official Rovo server |
| [Linear](integration.linear/README.md) | Linear's official server |
| [MCP Connections](integration.mcp/README.md) | Any other MCP server that has a public HTTPS address and supports MCP version 2026-07-28, with OAuth, a token or no sign-in |
| [Neon](integration.neon/README.md) | Neon's server for Postgres projects, for development and testing only |
| [Salesforce](integration.salesforce/README.md) | One Salesforce Hosted MCP Server. Sign-in is untested and probably needs a Branespace update first |
| [Stripe](integration.stripe/README.md) | Stripe's official server |
| [Vercel](integration.vercel/README.md) | Vercel's official server |
| [Webflow](integration.webflow/README.md) | Webflow's server, for workspaces hosted outside the EU |
| [Zapier](integration.zapier/README.md) | The apps you connected in Zapier |

</details>

<details>
<summary><strong>Channels</strong> · 12</summary>
<br>

Talk to your agent from an app you already use, while the computer running Branespace is awake and online. Each one is a private conversation with you, not a group channel. It needs an agent profile with:

- the computer plugin for your system, listed under **Devices**
- a model with tool support
- at least one tool selected under **Tools from apps & connections**, such as the one from Simple CRM. The profile from setup has none.

| Plugin | Where you talk |
| :-- | :-- |
| [Discord](channel.discord/README.md) | A direct message with your own Discord bot |
| [Email](channel.email/README.md) | Email from one address you pair, through a mailbox that allows password sign-in over IMAP and SMTP |
| [Google Chat](channel.googlechat/README.md) | A direct message with your own Google Chat app, on a Business or Enterprise Google Workspace account. Needs its own Google Cloud project with billing |
| [iMessage](channel.imessage/README.md) | An iMessage chat you pair (**macOS only**) |
| [Lark](channel.lark/README.md) | A one-to-one chat with your own app's bot in Lark or Feishu |
| [Mattermost](channel.mattermost/README.md) | A direct message with a bot on your Mattermost server |
| [Microsoft Teams](channel.teams/README.md) | A personal chat with your own Teams bot, on a work or school Microsoft 365 account. Needs a public Microsoft Dev Tunnel that you keep running |
| [Signal](channel.signal/README.md) | Your Signal Note to Self, through an unofficial client that can read all your new messages |
| [Slack](channel.slack/README.md) | A direct message with your own Slack app |
| [Telegram](channel.telegram/README.md) | A chat with your own Telegram bot |
| [WhatsApp](channel.whatsapp/README.md) | Your WhatsApp chat with yourself, through an unofficial client. WhatsApp may restrict accounts that use one |
| [Zulip](channel.zulip/README.md) | Direct messages with a bot in your Zulip organization |

</details>

<details>
<summary><strong>Skills</strong> · 37</summary>
<br>

Short guides that teach an agent to work with one tool or service. Except for **Shumbark scenes**, they work by running commands you approve on your computer, usually with a tool, key or developer app you set up first, and most don't work from a channel. They're written for macOS and Linux unless the list says **macOS only**. **Shumbark scenes** also runs on Windows.

The Google skills need your own Google Cloud project, and the Outlook and OneDrive skills need your own Microsoft Entra app.

| Plugin | What it does |
| :-- | :-- |
| [ActiveCampaign](skill.activecampaign/README.md) | Search contacts and deals and read their notes. After you approve, add or change a contact or deal, or add a note |
| [Asana](skill.asana/README.md) | Read projects, tasks and comments, and list attachments |
| [Base Records](skill.airtable/README.md) | Read Airtable bases and records, and create or change one after you approve |
| [Canva](skill.canva/README.md) | Find designs, read comments and export a design you choose (**macOS only**) |
| [ClickUp](skill.clickup/README.md) | Read tasks and comments, and add one after you approve |
| [DeepL](skill.deepl/README.md) | Translate text and check your usage |
| [DuckDB](skill.duckdb/README.md) | Ask questions about CSV, Parquet and JSON files on your computer |
| [Figma](skill.figma/README.md) | Read files and export selected frames as images, but only a few times a month on Figma's Starter plan or with a View or Collab seat |
| [Firecrawl](skill.firecrawl/README.md) | Search the web and extract content from public pages |
| [GitHub](skill.github/README.md) | Explore code, issues, pull requests and Actions, and post after you approve (**macOS only**) |
| [GitLab](skill.gitlab/README.md) | Explore projects, issues, merge requests and pipelines, and post after you approve (**macOS only**) |
| [Gmail](skill.gmail/README.md) | Search and read messages, and prepare drafts (**macOS only**) |
| [Google Calendar](skill.google_calendar/README.md) | Read events and check availability (**macOS only**) |
| [Google Contacts](skill.google_contacts/README.md) | Find and read contacts (**macOS only**) |
| [Google Drive](skill.google_drive/README.md) | Find files, and read Google Docs, Sheets and small text files, but not PDF or Office files (**macOS only**) |
| [Google Sheets](skill.google_sheets/README.md) | Read sheets, and add rows or update cells after you approve (**macOS only**) |
| [Higgsfield](skill.higgsfield/README.md) | Generate images and short videos after you see the estimated cost (**macOS only**) |
| [Hostinger Email](skill.hostinger_mail/README.md) | Read mail, and send a message after you approve it |
| [Local PDF](skill.pdf_local/README.md) | Extract text from a PDF or make a smaller copy, on your computer |
| [Mailopoly](skill.mailopoly/README.md) | Read your inbox and save a draft for review |
| [monday.com](skill.monday/README.md) | Read boards and items, and create or change items after you approve |
| [Notion](skill.notion/README.md) | Read shared pages and databases, and add notes or pages after you approve |
| [Obsidian](skill.obsidian/README.md) | List, search and read notes in one vault on your computer |
| [OneDrive](skill.onedrive/README.md) | Find OneDrive and SharePoint files, read small text files but not Word, Excel or PDF, and save a new text file |
| [Outlook Calendar](skill.outlook_calendar/README.md) | Read calendars, check availability and create an event without guests |
| [Outlook Mail](skill.outlook_mail/README.md) | Search and read messages, and prepare drafts (**macOS only**) |
| [QuickBooks](skill.quickbooks/README.md) | Read records and reports, and create or edit estimates in sandbox companies. Reading your real company first needs Intuit's app assessment |
| [Runway](skill.runway/README.md) | Generate images and short videos after you see the credit cost |
| [Shopify](skill.shopify/README.md) | Read products, collections and inventory, and recent orders after extra setup at Shopify |
| [Shumbark scenes](skill.shumbark/README.md) | Propose changes to a 3D scene for you to review in Shumbark Studio 3D |
| [Supabase](skill.supabase/README.md) | Read selected tables and files, and change one row at a time after you approve, in tables you set up for it |
| [Superhuman](skill.superhuman_mail/README.md) | Read threads and drafts, check free times and save a draft you approve. Needs a Business plan or higher with Ask AI on (**macOS only**) |
| [Todoist](skill.todoist/README.md) | Read projects, tasks and comments, and add a task or a comment after you approve |
| [Trello](skill.trello/README.md) | Read boards and cards. After you approve, create, change, archive or comment on cards |
| [Whisper](skill.whisper/README.md) | Transcribe up to the first 10 minutes of an audio or video file on your computer, as text or subtitles |
| [Zoom](skill.zoom/README.md) | Read meetings, recordings and transcripts, and schedule a meeting after you approve |
| [Zotero](skill.zotero/README.md) | Search your library and produce citations or BibTeX |

</details>

<details>
<summary><strong>Search</strong> · 7</summary>
<br>

Let agents search the web. SearXNG uses a server you run or choose. The others need your own API key.

| Plugin | What it does |
| :-- | :-- |
| [Brave Search](search.brave/README.md) | Web results from Brave Search |
| [Exa](search.exa/README.md) | Ranked web results from Exa |
| [Linkup](search.linkup/README.md) | Ranked web results from Linkup |
| [Parallel](search.parallel/README.md) | Ranked web results from Parallel |
| [Perplexity](search.perplexity/README.md) | Ranked web results from Perplexity |
| [SearXNG](search.searxng/README.md) | Web results from a SearXNG server that you run or choose |
| [Tavily](search.tavily/README.md) | Web results from Tavily |

</details>

<details>
<summary><strong>Agent stack</strong> · 10</summary>
<br>

The parts an agent is made of. You choose its engine, context compaction, memory and task router in profiles, so another plugin can take the place of any of them. There's one of each so far.

Setup normally adds Agentic Engine, Compaction, Vector Memory, Vector Relevance and Scheduler. Install the others when you need them.

| Plugin | What it does |
| :-- | :-- |
| [Agentic Engine](agentic_engine/README.md) | Runs the agent, with the model, memory and tools you choose in a profile |
| [Compaction](context.compaction/README.md) | Keeps long conversations within the model's context window |
| [Connections](core.connections/README.md) | Handles OAuth sign-in for the services you connect |
| [Link Filter](provider.public_text_link_filter/README.md) | Removes web links from an agent's final answer, where you choose to use it |
| [MCP Gateway](provider.mcp/README.md) | Lets agents call approved tools on MCP servers |
| [Scheduler](scheduler.local/README.md) | Runs tasks once or on a schedule, in your time zone |
| [Spatial Semantics](spatial.local_lexical/README.md) | Finds related conversations and records by shared words, without a model |
| [Task Router](profile.router/README.md) | Picks one of your saved profiles for each task, using a model you choose |
| [Vector Memory](memory/README.md) | Remembers useful facts and recalls them in later work |
| [Vector Relevance](relevance.local_vector/README.md) | Finds related conversations and records by meaning |

</details>

<details>
<summary><strong>Devices</strong> · 4</summary>
<br>

Let an agent run commands you approve on your computer, or read your smart home.

| Plugin | What it does |
| :-- | :-- |
| [Home Assistant](device.home_assistant/README.md) | Shows your smart home's devices and recent history, read-only |
| [Linux computer](agentic_computer_resource_local/plugins/provider.computer.local_linux/README.md) | Lets an agent run commands you approve on Linux |
| [Mac computer](agentic_computer_resource_local/README.md) | Lets an agent run commands you approve on a Mac |
| [Windows computer](agentic_computer_resource_local/plugins/provider.computer.local_windows/README.md) | Lets an agent run PowerShell commands you approve on Windows |

</details>

## Install a plugin

Before you install:

- Integrations don't work in the installed app yet. To use one, [run Branespace from source](#run-from-source).
- Some apps can't share a workspace yet if you want to back it up: Cutroom Studio with Simple CRM or Simple ERP, or Simple CRM, Simple ERP and Home Assistant together. With a database other than SQLite, Cutroom Studio and Home Assistant can't either. Uninstalling an app doesn't help, because its data stays.

Then:

1. In Branespace, open **System → Settings → Plugins Manager**, find the plugin and choose **Review install**. If the button isn't there, the plugin is already on your computer: open it, choose **Install** and go to step 3.
2. Check the version and, under **Registry listing**, the publisher. The first time, choose **Check package signing root** and compare all 64 characters of the fingerprint with `OFFICIAL_ROOT_SHA256` in [Branespace's source code](https://github.com/branespaceai/branespace/blob/ccd01ca01730a0224f64ddfeeb42cca58e214bd9/branespace/app/services/extensions/registry_acquisition/sources.py#L25). Choose **Trust this signing root** only if they match. Then choose **Install**.
3. Under **Installed**, choose **Enable**, then **Activate** and **Confirm activation**. If it can't activate yet, its details say what's missing.
4. For a model or web search, open **System → Settings → Connections**, choose **Add connection** and enter your API key or account details, or the address of the server you run yourself. For a skill, a channel, an integration or Home Assistant, follow the setup in its README. A channel's setup page is under **System → Modules**.
5. To open an app, choose **+ View** and pick it under **Installed modules**.
6. To use a new model or web search, to let an agent use Simple CRM, Simple ERP, Home Assistant or an integration, or to show 3D scenes in a conversation, open **System → Settings → Profiles** and edit the agent's profile. The model is under **Agent & model**, everything else under **Tools & connections**.
7. To have an agent work inside the 3D studio or the video editor, its profile needs the input setting **Unified tools, text and files** and at least one tool, such as `shumbark_show_scene` from Shumbark Studio 3D. Change the setting first:
   - In a profile without app tools, it's under **Tools from apps & connections → Conversation inputs**.
   - In a profile that already has app tools, it's **Input support** under **Agent & model**. Then select its tools again.

   Save the profile. In the app, choose **AI → Open Conversation** and pick it.

## Build your own

Start from one that does something similar.

| To build | Start from |
| :-- | :-- |
| A skill, in Markdown | [DuckDB](skill.duckdb/README.md) or [Notion](skill.notion/README.md) |
| A tool for agents | [Home Assistant](device.home_assistant/README.md) or [Simple CRM](crm.simple/README.md) |
| A model provider | [Ollama](provider.ollama/README.md) or [Mistral AI](provider.mistral/README.md) |
| An integration | [Linear](integration.linear/README.md) or [Stripe](integration.stripe/README.md) |
| A channel | [Telegram](channel.telegram/README.md) or [Slack](channel.slack/README.md) |
| An agent engine, compaction, memory or task router | [Agentic Engine](agentic_engine/README.md), [Compaction](context.compaction/README.md), [Vector Memory](memory/README.md) or [Task Router](profile.router/README.md) |
| An app with its own interface | [Simple CRM](crm.simple/README.md) and its [interface code](crm.simple/ui/) |

[Plugin anatomy](https://docs.branespace.ai/plugin-anatomy) explains the files, and the [Plugin SDK](https://docs.branespace.ai/sdk-today) lists what a plugin can declare.

The Registry can't list other publishers' skills yet, or their plugins with code. For now, people can import your skill in **Plugins Manager → Skills**. For a plugin with code, they can run Branespace from source.

<a name="run-from-source"></a>
<details>
<summary><strong>Run these plugins from source</strong></summary>
<br>

First [set up Branespace from source](https://github.com/branespaceai/branespace#run-from-source), which also creates a workspace. Then, in the same terminal, run this from the folder that contains your `branespace` checkout. The commands are written for macOS and Linux.

```sh
git clone https://github.com/branespaceai/branespace_plugins.git
branespace plugins list \
  --home "$BRANESPACE_DEMO_HOME" \
  --plugin-source-root ./branespace/plugins \
  --plugin-source-root ./branespace_plugins \
  --plugin-source-root ./branespace_plugins/agentic_computer_resource_local/plugins
```

Then follow the [local startup steps](https://github.com/branespaceai/branespace/blob/main/shell/web/README.md#local-startup). They start Branespace with the same workspace and the same three folders, and also need a `branespace_web` checkout. In each new terminal, run `. .venv/bin/activate` in your `branespace` folder before any `python` command. Install the plugin from **Plugins Manager**. Most plugin READMEs also list the commands.

</details>

## Good to know

- **Trust.** A plugin's Python code runs with your account's privileges, not in a sandbox. Install only what you trust.
- **Versions.** Each plugin has its own version. A release is identified by its commit and folder together.
- **Names.** Product names belong to their owners. Using them here doesn't mean they endorse these plugins.
- **License.** [AGPL-3.0-only](LICENSE), except where a component carries its own notice.

<!-- Owner decision, 2026-11-10: this repository's root may hold any number of plugin folders, despite the 15-entry limit. Individual plugins keep their own structure rules. -->
