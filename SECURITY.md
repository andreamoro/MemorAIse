# Security

## Report a problem

Please don't open a public issue for a security problem. Use [Report a vulnerability](https://github.com/andreamoro/MemorAIse/security/advisories/new) instead, which only the maintainer can read. Say what you did, what happened, and which version you have. Setup and the dashboard show it.

Only the newest version gets fixes.

## What it protects, and what it doesn't

- **It is made for a local network that you trust.** Traffic is plain HTTP, so somebody who can listen in could copy a password or a token. Don't open its port to the internet. From outside, use a VPN or an HTTPS reverse proxy.
- **Only this computer can reach it** until you choose your network in the setup.
- **Each project file holds a token for one project on one computer.** Removing the computer or project on the Access page ends it at once. The connect command keeps the file out of git.
- **A new computer needs your yes.** Compare the code that it shows with the one in the dashboard.
- **The server can run programs on every connected computer,** with that user's rights. It hands out the setup, `connect.py` and the agents' hooks, and since 0.67.0 connected computers fetch new ones by themselves. They check that an update comes from the server that allowed them. This doesn't help if somebody controls that server, or listened in on the network while the computer was allowed.
- **What one agent saves, the others read.** A person or an agent with access to a project can write text that misleads the others. Give access only to people and computers you trust.
- **Secrets aren't detected.** Don't let agents save passwords. The database, and every backup of it, is not encrypted, and also holds the GitHub token if you connect one. Use a token for as few repositories and permissions as possible.
- **Setup downloads programs:** uv from astral.sh, and llama.cpp from llama.app if you choose a model that needs it. The versions of the Python packages are fixed, with checksums, in `server.py.lock`.

[How safe allowing a computer is](docs/connect-agents.md#how-safe-allow-is)
