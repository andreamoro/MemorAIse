# <img src="docs/images/logo.svg" alt="MemorAIse!" height="64">

**The place where you decide, and all your agents follow.**

On Monday, the agent on your laptop moves the project to DuckDB. On Tuesday, a session still open on your desktop believes in FalkorDB, and tries to save a plan for tuning it. **MemorAIse! refuses the outdated save, gives the agent the newer decision, and leaves the last word to you.**

[![Watch the introduction video, 2 minutes](docs/video/poster.png)](docs/video/MemorAIse-intro.mp4)

Claude Code, Qwen Code and Mistral Vibe work from the same decisions, on all your computers. It runs on your own network, in one SQLite file.

## Why you'll want it

You run more than one agent. Each remembers something, and nobody is in charge. With MemorAIse!, you are.

### 🛡️ Old context can't overwrite your decision

Every topic has one current decision. To change it, an agent must have seen the newest version, or its save is refused, every time. The versions it replaced stay in the history, so you can see how the project got from JSON files to FalkorDB to DuckDB, who changed it and why.

### ⚖️ You settle it, once

Two agents or ten: if they disagree, all their versions are on one card, with who wrote each and why. Pick one, and that is what every agent gets from then on.

![Three agents want to change the database decision. The current one stays, and all versions wait on one card for you to choose](docs/images/conflicts.png)

### 🙋 One list of what your agents need to know

An agent that needs you to decide leaves a question, and it stays open for all of them. Answer it once, from any agent or the dashboard. Your answer becomes the decision, and agents hear it while they work.

![Open questions of the agents, each with an Answer button](docs/images/questions.png)

### 🚧 Who builds what, and what comes next

Agents claim an issue before they build it, so two computers don't build the same feature. An issue that is taken or **on hold** is refused to the others. The decision tree shows what can be built next, and what waits for your answer or for another decision.

![The decision tree, with what can be built next](docs/images/decision-tree.png)

Connect a GitHub repository, and its issues appear next to the questions and decisions that belong to them, with the branches on all your computers, pushed or not. [The GitHub connection is optional](#the-github-connection-is-optional)

![Two issues being built, with their branches, questions and decisions. Issue 14 is marked as being on more than one computer](docs/images/work.png)

## And what you'd expect from a memory

- **It loads and saves by itself.** Connect a project once. Agents load its decisions when a session starts, and are told to save new ones. There is no `CLAUDE.md` or `AGENTS.md` to maintain for it.
- **It finds things by meaning,** and keeps notes and mistakes too, so the next agent doesn't hit the same wall.
- **It stays with you.** One file on your own network, with no cloud account and no subscription.
- **It takes in what you have,** such as an `open-items.md` or what your agent kept in its own memory, with [an import](docs/dashboard.md#questions).
- **It can tidy up.** An optional small model on your own server suggests one text for topics that say the same, and clearer wording for long ones. You accept, edit or refuse. [What it can and can't do](docs/how-it-works.md#drafts-by-a-text-model)
- **One script installs and updates it.** `setup.sh` puts everything in place and starts the server. When a new version is out, run it again: it fetches the new version, backs up your data and keeps your settings. If the new version doesn't start, the old one comes back. On Windows, you download the new version and run its `setup.ps1`.

**How is this different from other memory tools?** Most of them keep what happened. MemorAIse! keeps what you decided. [See how it compares](comparison.md) with ai-memory, funes, Mem0, Basic Memory and others, and when one of those suits you better.

## Start

**1. Install the server** on one computer that is always on, or just your own.

**Linux and macOS**

```bash
git clone https://github.com/andreamoro/MemorAIse.git MemorAIse-setup
cd MemorAIse-setup
bash setup.sh
```

**Windows**, in PowerShell

```powershell
git clone https://github.com/andreamoro/MemorAIse.git MemorAIse-setup
cd MemorAIse-setup
powershell -ExecutionPolicy Bypass -File setup.ps1
```

It asks what you want to do. Choose **Install the server**, and whether only this computer or your whole local network should reach it. It installs [uv](https://docs.astral.sh/uv/), which brings Python, if that is missing. Setup copies what it needs to `~/MemorAIse`, so you can delete the cloned folder afterwards. [Without git, or with one command](docs/install.md)

**To update** on Linux and macOS, run `bash ~/MemorAIse/setup.sh` and choose **Get the newest version**. On Windows, get the new version with `git pull`, run its setup and choose **Update the server**. [More on updating](docs/install.md#update)

**2. Open the dashboard** at the address that setup prints. Sign in and create a project.

**3. Connect your agents.** On each computer, open the same address and choose **Connect this computer**. Run the command it shows in the project's folder. It shows a code: allow the computer with that code in the dashboard, and open your agent in the folder. From then on it loads and saves decisions by itself.

## The local AI is optional

[llama.cpp](https://github.com/ggml-org/llama.cpp), with its program `llama-server`, runs small AI models on your own computer. Setup asks whether you want one of these two, and installs llama.cpp only if you do. MemorAIse! works without both.

| Model | What it's for | Without it |
|---|---|---|
| **EmbeddingGemma**, 612 MB | Works out how similar two texts are in meaning. Search, possible overlaps, duplicates and topics that belong together use it. | A smaller built-in model does most of that and needs no llama.cpp. It is a download of 135 MB and finds less. |
| **Ministral 3 3B**, 2.15 GB | Suggests clearer wording, and one text for several topics. You accept, edit or refuse. | You write these texts yourself. |

Neither takes decisions or talks to your agents, and your texts stay on your own network. You can also turn off comparing by meaning with `vectors = false`. Search then goes by words only, only equal texts count as duplicates, and there are no possible overlaps and no suggestions for topics. [Choosing in the setup](docs/install.md), [settings](docs/settings.md), [how well it works](docs/how-it-works.md#search)

## The GitHub connection is optional

MemorAIse! works without GitHub, and then still shows who works on what, and the branches. If you connect a repository, you also see its open issues, which of them can be built next, and which are blocked by another one.

The admin sets it up in the dashboard, for each project: open the project's **Settings**, then **GitHub**, and choose the token and the repository. The repository can have another name than the project.

| What you want | Token |
|---|---|
| Read the issues of a public repository | None. GitHub then allows fewer requests, and "blocked by" isn't read. |
| Read the issues, also of a private repository | A fine-grained token with **Issues: Read-only** |
| Also let MemorAIse! set the label "on hold" on issues | A fine-grained token with **Issues: Read and write** |

Give the token only the repositories that you want to connect. MemorAIse! writes nothing but that label, and only if you allow it. The token is stored on your server, in the database and its backups, and is **not encrypted**. Agents never get it. [How to connect it, step by step](docs/dashboard.md#connect-github)

## Documentation

![The projects in the dashboard](docs/images/projects.png)

Everything else is in the [documentation](docs/README.md), which is also under **Help** in the dashboard: [installing](docs/install.md), [connecting agents](docs/connect-agents.md), [daily use](docs/daily-use.md), [the dashboard with pictures](docs/dashboard.md), [settings](docs/settings.md), [backup](docs/backup.md), [problems](docs/troubleshooting.md), [adding an agent](docs/add-an-agent.md) and [how it works](docs/how-it-works.md).

## Before you rely on it

- **It is young, and I tested it on Linux only.** macOS and Windows have setups, but they still have to be tested, and that's where I count on you. If something fails there, [report the bug](https://github.com/andreamoro/MemorAIse/issues/new/choose). If it works, [tell me in the discussions](https://github.com/andreamoro/MemorAIse/discussions), with your system and its version.
- **The agents were tested with a stand-in for the AI.** Claude Code, Qwen Code and Vibe ran for real, but how well a real model follows the rules wasn't measured. An agent can still ignore a decision.
- **Traffic is plain HTTP.** Use it only on a network you trust, and don't open its port to the internet. From outside, use a VPN. [More on that](docs/install.md#before-it-leaves-the-local-network)
- **The server can run programs on the computers connected to it,** because it keeps their connectors up to date. Keep it as safe as those computers. [How safe it is](SECURITY.md)

## Bugs and ideas

- **Something doesn't work?** [Report the bug](https://github.com/andreamoro/MemorAIse/issues/new/choose). Issues are only for bugs.
- **An idea, a question, or something you made with it?** [Start a discussion](https://github.com/andreamoro/MemorAIse/discussions).
- **A security problem?** Please use the [private way](SECURITY.md) instead.

## Upcoming

- Connecting local and online AI agents from the dashboard. The Projects page has a panel for it that doesn't work yet.

## Licence

MemorAIse! is open source under the [Apache License 2.0](LICENSE). You may use, change and sell it, also in a company. If you pass it on, changed or not, keep the licence and the credit in the [NOTICE](NOTICE) file. The icons and the font in the dashboard have [their own licences](docs/credits.md).

Do you use it at work? You don't have to say so, but Andrea would like to hear about it.
