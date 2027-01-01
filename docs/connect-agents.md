# Connect projects and agents

Do this in each project, on each computer you work on. Below, `HOST` is the server's network address.

1. **Create the project**, once. Open `http://HOST:7400` in a browser and sign in as `admin`, with the password that setup showed. Choose **New project** and name it.

   ![Naming a new project](images/new-project.png)

2. **Run the connect command** on the computer to connect, in the project's folder. It needs Python 3.8 or newer, and nothing from GitHub, because the server offers the script itself.

   ```bash
   curl -fsSL http://HOST:7400/setup.sh | bash
   ```

   ```powershell
   irm http://HOST:7400/setup.ps1 | iex
   ```

   To copy it with the right address, open `http://HOST:7400` on that computer and choose **Connect this computer**. You don't have to sign in there. On the server itself you can also open it as `localhost`: the command then holds the server's network address, so it works on other computers too.

   ![The command for a new computer, on the sign-in page](images/connect-computer.png)

   It opens with the version of the server and its address. The first time, it then lists the agents it finds and asks which ones to connect. It changes nothing for the others. In a folder that is connected already it asks nothing: it updates the agents that are connected there and says to which version, or that all is up to date. A green ✓ or a red ✗ shows whether it worked.

   ![Setup asking in the terminal which agents to connect](images/terminal-setup.png)

3. **Allow the computer.** The command shows a code, such as `K7P-42M`, and waits. In the dashboard, on any device where you are signed in, open **Access**. The computer appears there by itself. Check that the code is the same.

   ![A computer that wants to connect](images/allow-request.png)

   **Allow** has two steps. First compare the code and say which computer it is. If you added this computer before, choose it from the list instead of creating a new one. The name can differ, because MemorAIse! recognises a computer by its token.

   ![Allowing a computer](images/allow-dialog.png)

   Then choose the project of that folder. For a first-time project, choose **Create a new project**: the folder's name is filled in, and you can change it. **No project for now** only allows the computer.

   ![Pairing the folder with a project](images/allow-project.png)

   If that folder holds several parts of the same project, tick **Its subfolders are parts of this project**. [What that does, and when not to](#a-folder-with-subfolders)

   The command then finishes by itself. At the end it tests the project file with the server, and the dashboard shows the computer as connected, with its agents. Without a project it changes nothing in the folder and connects no agent: run it again when you want to pair one. For another project, run it in that project's folder. If the computer may use that project already, it only asks which one it is.

4. **Open the agent in that folder.** The first time, any agent may ask for your approval, such as whether you trust the folder. The command already approved MemorAIse! itself where the agent lets it. The decisions load by themselves. The command ends with what to try first:

   | In the agent | What it does |
   | --- | --- |
   | `/list-memories` | shows what is saved, and what waits for you |
   | `/import-memories` | sends what the agent knows already, for you to choose from. Once per agent |
   | `/import-questions` | does the same with a list you kept, such as `open-items.md` or `TODO.md` |
   | `/add-memory TEXT` | saves a decision, note or mistake |

To name the agents beforehand, add them: `curl -fsSL http://HOST:7400/setup.sh | bash -s -- connect http://HOST:7400 claude qwen vibe`. In PowerShell: `& ([scriptblock]::Create((irm http://HOST:7400/setup.ps1))) -Connect http://HOST:7400 -Agent claude,qwen,vibe`.

## Add or update an agent on a connected computer

In the dashboard, **Missing an agent?** beside a computer on the [Access page](dashboard.md#access) lets you choose the agents and gives you the command.

Without naming an agent, run the same command again in the project's folder. It asks for no code: it updates the agents that are connected there, and shows how to add another. To add or update only one, name it as above. The others stay as they are.

If you run it in a folder without a project, it says so. Press Enter to connect that folder. If you meant another one, type its number, and nothing changes where you are:

```text
~/code/newsletter is a new folder: it has no project yet.

  1  Connect it to a project
  2  Go to ~/code/web-crawler, which has web-crawler
  0  Exit

What do you want to do? [1]:
```

It finds folders that were connected or used with this version, and those in your home folder, down to 4 levels. On macOS only the first kind, because looking through your folders would make macOS ask for permission.

A new folder can need a code, because you choose or create its project in the dashboard. The computer isn't connected again. A computer that you connected with a downloaded file has to be allowed once for that, because the file is good for one project only. The dashboard then knows which computer asks.

## Updates reach the folders by themselves

After an update of the server, you don't have to run anything in the folders:

- **On the server's own computer**, setup updates every connected folder at the end, and lists them.
- **On every other computer**, the first agent that opens or gets a message notices that the server is newer. It updates all connected folders there, beside your work, and the next agent tells you in one sentence. Open sessions go on. Qwen Code and Mistral Vibe use what is new after a restart.

Each folder keeps the agents that you chose. Folders that were moved or deleted are skipped. If something fails, the agent says which folder and why, or asks you to run the connect command.

A computer with 0.66.0 or older needs the connect command one last time, in any connected folder.

**An agent that is too old can't use the server until it is updated.** It tells you so, with the command to run, and saves nothing until then. Since 0.76.0 the server refuses 0.66.0 and older. Newer ones all work, however many versions behind they are, because most versions change nothing between agent and server. When one does, the server refuses the versions before it. A refused computer still updates itself if it can, and then you only restart the agents that are open.

## When the server's IP address changes

A new router often gives the server another address. The computers don't depend on it. The connect command shown in the dashboard uses the IP address, because that always works for the first contact. The connector then looks for the server's name in the local network, such as `fedora.local`. If the name leads to the same server, the project file keeps it, and also the last IP address for a day when the name doesn't work. The connect command says at its end which of the two it uses.

- **Finding a name:** Linux needs the Avahi service on the server, which most desktops have. macOS and Windows find such names by themselves. If a firewall is on, it must allow mDNS (UDP port 5353).
- **Without a name:** after a change of address, open the dashboard on the server's computer, choose **New computer**, and run that command in the project's folder. The computer doesn't have to be allowed again. To avoid it, let your router always give the server the same address.
- **The firewall on the server:** the rule that setup made is only for the network of that time. If your new router uses other addresses, such as `10.0.0.x` instead of `192.168.1.x`, run the setup again on the server and open the port again. On Windows, set the new network to private.
- **A fixed address in the settings:** if `host` in `MemorAIse.toml` is an IP address, change it there too. Setup's choice for the local network, `0.0.0.0`, works with any address.
- **Your bookmarks:** `http://fedora.local:7400`, with your server's name, opens the dashboard after a change too.

## With Tailscale, also away from home

If Tailscale runs on the server, setup ends with the address that works on any network, such as `http://fedora.tail1234.ts.net:7400` or `http://100.x.y.z:7400`. For a computer that also works away from home, run the connect command with that address. To get it, open the dashboard at that address and choose **New computer**.

The connector then keeps that address, at home too. If you connected such a computer with its address at home before, run the command once with the Tailscale address, in each project's folder.

When setup opens the server's firewall, it asks to do so for the local network and for Tailscale. If you opened it before you had Tailscale, run `bash ~/MemorAIse/setup.sh --lan` once more. MemorAIse! doesn't need Tailscale, and never starts or changes it.

## A folder with subfolders

A project file counts for its folder and everything below it. So decide which of these two you have:

| | One project with several parts | Several separate projects |
|---|---|---|
| Example | `shop` with `frontend`, `backend` and `docs` | `code` with `blog`, `crawler` and `shop` |
| Memory | One, shared by all subfolders | One for each subfolder, and none can read another |
| Where to run the connect command | Once, in the folder above | In each subfolder, and choose its project |
| Project file | One, in the folder above | One in each subfolder, and **none in the folder above** |
| **Its subfolders are parts of this project** | Tick it | Leave it off |

**What the checkbox does.** Each subfolder gets its own [area](daily-use.md#what-an-entry-is), named after it: work in `Front End` goes to the area `front-end`. Agents are told so when a session starts. What applies to more than one part gets no area. If an agent works inside a subfolder and saves a new topic without an area, MemorAIse! fills it in. Only the first level counts, so `frontend/src` belongs to `frontend`. All areas stay in the project's one memory, so every agent still sees the decisions of the other parts.

![The checkbox for a folder with subfolders, and its warning](images/allow-subfolders.png)

**Don't tick it for separate projects.** They would all share one memory, and a decision for one would count for the others. Refuse the request, and run the command in each subfolder instead. If the folder above already has a `MemorAIse.project.toml`, move it away first, because the command would use that one and not ask for the subfolder's own project.

**Open your agents in the folder above**, not in a subfolder. Qwen Code finds the MemorAIse! tools only in the folder where you ran the command. Claude Code finds them in a subfolder too, but may ask for approval there.

On a computer that is allowed already there is no Allow window, so the command asks the same question in the terminal. To change it later, add this line to `MemorAIse.project.toml`, or remove it, and start a new session:

```toml
areas = "subfolders"
```

It counts for this computer's folder. What is saved already stays in its area. You can move it on the [Areas page](dashboard.md#areas).

## With a downloaded file instead

On the **Access** page, choose **Download a file instead** beside the project, and save it in the project's folder. The page then leads you through the rest. The file has the project and the computer in its name, such as `MemorAIse.project.web-crawler.home-laptop.toml`, so you can download several at once. The connect command renames it to `MemorAIse.project.toml`, and doesn't need an Allow, because the file holds the token already. If the folder already has a file with that name, delete the old one first.

![Step 1 in the dashboard: save the project file](images/project-file.png)

![Step 2 in the dashboard: choose the agents and copy the command](images/connect-agents.png)

![Step 3 in the dashboard: start working](images/start-working.png)

## What the command changes

Once allowed, it writes `MemorAIse.project.toml` in the project's folder. If you downloaded the file, it renames that one. If an older file for the same project is there, the new one replaces it. If the files are for different projects or servers, or it is not clear which is newer, it changes nothing and lists them, so that you choose.

**If the file in the folder no longer works,** for example because a newer one was made, the command says so and gets the right one. It asks first if the newer file is in use in another folder, and shows a code to allow if this computer isn't known any more.

**Agents that are open already:** Claude Code takes the tools by itself within a few seconds, without a restart. For the others, and if `.mcp.json` was only just made, the command tells you to restart them.

Afterwards the agents use the memory by themselves: they read, search, save, pass on your answers and claim work without asking you. Only retiring an entry still needs your yes.

| Where | What |
|---|---|
| `~/.local/share/MemorAIse` | `connect.py`, the connector between the agent and the server, `memories.py`, the `memoraise` command, and `computer.json`, this computer's key and tokens. Only your user can read that file |
| `.mcp.json` in the project | the MCP server, for Claude Code and Qwen Code. Other servers in the file stay |
| `.claude/settings.local.json` in the project, for Claude Code; Qwen Code's own list of approvals | your approval of this one server in this one project, so that the agent doesn't ask. For Claude Code also the permission to use the tools without asking, except to retire an entry. It is kept out of git, so other people approve it for themselves |
| the agent's own settings | loading and saving by itself, and the [commands](daily-use.md#manage-memories-from-the-console) such as `/add-memory`. For Qwen Code and Vibe also the same permission, and for Vibe the MCP server, because it can't read `.mcp.json` |

This is what it adds to `.mcp.json`, if you prefer to do it by hand. On Windows, it is `python` and `${USERPROFILE}`.

```json
{ "mcpServers": { "MemorAIse": { "command": "python3", "args": ["${HOME}/.local/share/MemorAIse/connect.py"] } } }
```

It holds no token, so you can commit it. Whoever clones the project still needs their own project file and the command above.

The connector is the same for every project. When it starts, it looks for `MemorAIse.project.toml` in the current folder, then in the folders above, but not in your home folder. It doesn't look for the longer name that a download has. Without that file the agent gets no MemorAIse tools, so it can't end up in another project. In such a folder Vibe can say that MemorAIse failed to connect. That is harmless.

**Other computers.** Each computer has its own token for each project, so you can untick one project or remove one computer without touching the rest. You can also choose **New computer**, then **add it by hand**, and copy the files to it yourself.

**Other people.** See [People](dashboard.md#people).

## The project file is a secret

`connect.py` keeps it out of git by adding it to the repository's local `.git/info/exclude`. It refuses a file that is committed, which also means a cloned repository can't point your agents at someone else's server. A new git worktree or clone needs its own copy of the file, unless it is in a folder below the project's. Copy it, or run the connect command there, which gives it the same token. Without it, an agent there doesn't get claims or decisions.

The same goes for a file that still has its downloaded name. Nothing keeps that one out of git until you run the connect command, so don't commit in between.

If the server's address changes, change `url` in the project files.

## How safe Allow is

- **Compare the code.** Anyone on your network can ask to be allowed, under any name. Only the code tells you that it is your computer.
- **The code alone is worth nothing.** The answer goes only to the computer that asked, which holds a secret that is never shown.
- **The address is only information.** A computer is recognised by its key, not by its IP address or name.
- **The key** fetches project files for the projects that this computer may use, and opens no memory itself. **Remove** on the Access page ends it at once, with all its tokens.
- **The server decides what runs on the connected computers.** Its updates of `connect.py` and the agents' hooks arrive without anybody typing a command. So whoever controls the server can run programs on every computer that is connected to it, with that user's rights. Keep the server, and the account it runs under, as safe as those computers.
- **Nobody else can send updates.** A computer takes them only with a proof made from its key, so another computer that has the server's address, for example in another network, can't. This doesn't protect against somebody who listened in on your network while the computer was allowed, because the key was sent then.
- **Traffic is plain HTTP**, so somebody who can listen in on your network could copy a token. [More on that](install.md#before-it-leaves-the-local-network)

## Add or disconnect an agent

Run this in the project's folder. It lists the agents, and you type the numbers of those to connect or disconnect:

```bash
curl -fsSL http://HOST:7400/setup.sh | bash -s -- agents
```

In PowerShell: `& ([scriptblock]::Create((irm http://HOST:7400/setup.ps1))) -ChooseAgents`.

To name them instead, end with `connect vibe` or `remove claude` in place of `agents`. In PowerShell, `-Agent vibe` or `-Remove claude`. The names are `claude`, `qwen` and `vibe`.

An agent that is disconnected loses its hooks and commands, and in that project it no longer uses the MCP server. The saved memories stay.

If an agent could not be connected, the Access page says why, and the next run of the connect command tries it again. If one of its settings files is only read-only, the command offers to make it writable.

Next: [daily use](daily-use.md). To support an agent other than these three, see [Add another agent](add-an-agent.md).
