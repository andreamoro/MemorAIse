# Install the server

Pick one computer that is always on, or just your own.

**Linux and macOS**, with git:

```bash
git clone https://github.com/andreamoro/MemorAIse.git MemorAIse-setup
cd MemorAIse-setup
bash setup.sh
```

**Windows**, in PowerShell:

```powershell
git clone https://github.com/andreamoro/MemorAIse.git MemorAIse-setup
cd MemorAIse-setup
powershell -ExecutionPolicy Bypass -File setup.ps1
```

Without git, download the ZIP file from [the latest release](https://github.com/andreamoro/MemorAIse/releases/latest), unzip it and run the same setup in its folder. Setup copies what it needs to `~/MemorAIse`, so you can delete the downloaded folder afterwards.

Setup asks what you want to do: install or update the server, connect the agents in a project's folder, or remove the server. For the server it then asks these things. When you update, your earlier choices are kept:

- **Who should reach the server?** Only this computer, or every computer on your local network. Choose the network if your agents work on more than one computer.
- **Which model for search by meaning?** The built-in model, which needs nothing else. Or EmbeddingGemma in llama.cpp, which [finds more](how-it-works.md#search). Or an embedding server that you already run.
- **Should a text model write drafts?** Ministral 3 3B can draft texts in [Reduce topics](dashboard.md#drafts-by-a-text-model). Everything works without it, so Enter means no. An update from before 0.44 asks this once, at the end.
- **Start MemorAIse! with this computer?** On macOS and Windows that means when you sign in.
- **Open the port in the firewall?** Only for the local network, if a firewall is on, and only for your local network. It handles Windows Firewall, `ufw` and `firewalld`, and needs your administrator password. The macOS firewall works per program, so there it lets the server's Python through instead. On Windows, the network must be set to private.

On Linux and macOS, setup then lists the settings, before it installs anything. Press Enter to use them, or type the number of one to change it:

```
The settings for the new server:
  1  Who can reach the server    every computer on your local network, at http://192.168.1.20:7400
  2  Port                        7400
  3  Start with this computer    yes
  4  Firewall                    lets other computers reach the server
  5  Automatic backups           every day at 03:00, kept for 5 days, in backups
  6  Database                    /home/you/.local/share/MemorAIse/MemorAIse.db
  7  Search by meaning           the built-in model
  8  Text model for drafts       none
Press Enter to use these, or type the number of one to change:
```

To skip the first questions, start it with an option: `--lan` for the local network (`-Lan` on Windows). To answer the others beforehand, add `--autostart yes` and `--firewall yes`, or `no` (`-AutoStart`, `-Firewall`), and `--search` (`-Search`) with `built-in`, `llama.cpp` or the address of an embedding server, and `--text-model` (`-TextModel`) with `yes` or `no`. Where nobody can answer, it starts with the computer, leaves the firewall alone, and uses the built-in model and no text model.

If you choose EmbeddingGemma, setup looks for llama.cpp on this computer. If it is missing, setup installs it with [its own installer](https://llama.app/docs/installation), on Windows with `winget` if that is there. Then it starts it as a service of its own, `memoraise-embeddings`, which only this computer can reach. That service first downloads the [model](https://huggingface.co/unsloth/embeddinggemma-300m-GGUF) (612 MB, under Google's [Gemma terms](https://ai.google.dev/gemma/terms)) in the background, so setup doesn't wait for it and you can use MemorAIse! at once. Until the model is there, search uses the built-in one. Then it switches by itself, without a restart. The dashboard's [Projects page](dashboard.md#projects) shows the percentage, and so does setup if you run it again. A download that stops is tried again every 30 seconds, also after a restart of the computer, and goes on from where it was.

If you say yes to the text model, setup installs llama.cpp in the same way if it is missing. The server then downloads the [model](https://huggingface.co/unsloth/Ministral-3-3B-Instruct-2512-GGUF) (2.15 GB, under the Apache 2.0 licence) in the background, and goes on from where it was if that stops. The [Settings of a project](dashboard.md#settings) show how far it is, and so does the Projects page. It takes about 3 GB of memory, only while it writes.

The script installs [uv](https://docs.astral.sh/uv/) if it is missing, puts the program in `~/MemorAIse`, starts the server, and prints the dashboard's address and password. Run it again to update: it backs up your data first and keeps your settings. It also deletes [backups older than 5 days](backup.md).

It needs about 700 MB of disk and 600 MB of memory, EmbeddingGemma another 612 MB of disk and more memory, and the text model 2.15 GB of disk. Without the built-in search model (see [Search](how-it-works.md#search)) it needs far less.

Your settings and data are apart from the program, so replacing the program never touches them:

| | Linux and macOS | Windows |
|---|---|---|
| Program | `~/MemorAIse` | `~\MemorAIse` |
| Settings, `MemorAIse.toml` | `~/.config/MemorAIse` | `%APPDATA%\MemorAIse` |
| Database and its backups | `~/.local/share/MemorAIse` | `%LOCALAPPDATA%\MemorAIse` |

If you use `XDG_CONFIG_HOME` or `XDG_DATA_HOME`, setup follows them. On a computer where you also work with agents, `~/.local/share/MemorAIse` holds the connector too. They don't get in each other's way, but don't delete that folder to remove the connector.

## Sign in

Setup ends with every address of the dashboard and what each is for, after an update or a change of settings too:

```
Version 0.37.3

Dashboard. Type the whole address in the browser, also http:// and :7400
  On this computer      http://localhost:7400
  On other computers    http://fedora.local:7400   (its name, which stays when the IP address changes)
    or                  http://fedora.home:7400   (the name that your router gives it)
    or by IP address    http://192.168.1.20:7400
```

If Tailscale runs on this computer, its name and address there follow, for [computers away from home](connect-agents.md#with-tailscale-also-away-from-home). A name is there only if it leads to this server. If the server accepts only this computer, setup says so, and how to change that.

Open one of them, and sign in as `admin` with the password it showed.

![The sign-in page](images/sign-in.png)

On other computers you don't need to sign in. **Connect this computer** shows the command that [connects them](connect-agents.md). The `setup.sh` that the server hands out for that never installs a server.

## Which version

Every menu has `0  Exit`, which changes nothing.

Setup prints the installed version when it starts, and the version it brings, so that you notice an old folder. If both are the same, it says that there is nothing to update, and Enter leads to the settings, on Windows to connecting agents. At the end it prints the version that is installed now. It asks before an older version replaces a newer one, and then the answer is no unless you say yes.

## Change the settings

On Linux and macOS, run `bash ~/MemorAIse/setup.sh` on the server's computer. It first prints the settings in place. Choose **Change the settings**, type the number of the one to change, and press Enter when the list is right. Setup then asks before it restarts the server. If the server doesn't start with the new settings, the earlier ones come back.

A new folder for the database must exist already. Setup stops the server, moves the database and its backups there, and starts it again.

If the server's address or port changes, run the connect command again in the projects that you connected before. The dashboard shows it on the **Access** page, under **New computer**.

On Windows, run the setup again and choose **Choose the models for search and for drafts**, or start it with other options, or edit `MemorAIse.toml`. The other settings are only in [that file](settings.md).

## Update

**From git, on Linux and macOS.** On the server's computer, run:

```bash
bash ~/MemorAIse/setup.sh
```

Choose **Get the newest version**. `bash ~/MemorAIse/update.sh` does the same without the menu.

It gets the new version from the git repository and prepares everything while the old one keeps running. Then it asks before it restarts: it stops the service, backs up your data, replaces the files and starts the service again. Your settings stay. If the new version doesn't start, or you interrupt it, the old version comes back with the data it had. Agents can't reach the server during the restart.

The repository's address is in `MemorAIse.toml`, as `repository` under `[update]`. If a server from before the publication has none, it asks once, and Enter means `https://github.com/andreamoro/MemorAIse.git`. Your own copy works too, if git on that computer may read it. There is no such script for Windows.

**From a downloaded folder, also on Windows.** Get the new version with `git pull` or as a ZIP file. Run the setup there, and choose **Update the server**. The old version keeps running until setup has everything and you agree to the restart. If you say no, it goes on, and you can run the setup again later. At the end, setup brings the connected folders on this computer up to date and lists them. [The other computers do it themselves](connect-agents.md#updates-reach-the-folders-by-themselves). It updates the agents that are connected there without asking.

**Back to a version before 0.44.** If `MemorAIse.toml` has a `[text_model]` section, delete it first. Older versions don't know it and won't start with it.

**From 0.23 or older.** Settings and data were in `~/MemorAIse` then. The setup backs up your data, and moves both to their new places. Paths that you set by hand keep pointing to the same places. If the move is interrupted, nothing is lost, and the next run of the setup finishes it. With `update.sh`, the move happens at the update after this one, or when you run the setup.

## Remove

Run the setup and choose **Remove the server**, or start it with `uninstall` (`-Uninstall` on Windows). It takes along the firewall rule and the embedding server that setup added, but not llama.cpp. The program, your settings and your data stay until you delete them. Setup prints where they are. If you install again later, it finds them.

## Install with one command

The same setup, without downloading the folder first. It runs a script from the internet at once, so read [setup.sh](https://github.com/andreamoro/MemorAIse/blob/main/setup.sh) or [setup.ps1](https://github.com/andreamoro/MemorAIse/blob/main/setup.ps1) before if you like.

```bash
curl -fsSL https://raw.githubusercontent.com/andreamoro/MemorAIse/main/setup.sh | bash                  # asks who should reach the server
curl -fsSL https://raw.githubusercontent.com/andreamoro/MemorAIse/main/setup.sh | bash -s -- --lan      # your whole network
```

```powershell
irm https://raw.githubusercontent.com/andreamoro/MemorAIse/main/setup.ps1 | iex
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/andreamoro/MemorAIse/main/setup.ps1))) -Lan
```

## Before it leaves the local network

Traffic is plain HTTP, so tokens and passwords are readable by anyone who can watch the network. Use it only on a network you trust. For access from elsewhere, use a VPN such as WireGuard or [Tailscale](connect-agents.md#with-tailscale-also-away-from-home), or put an HTTPS reverse proxy in front and keep `host = "127.0.0.1"`. Do not open port 7400 to the internet.

Next: [connect your projects and agents](connect-agents.md).
