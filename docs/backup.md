# Backup and restore

The server copies its database every night at 3:00 to the `backups` folder beside it, `~/.local/share/MemorAIse/backups`, and deletes copies older than 5 days. If the computer was off at that time, it does so at the next start. Change this on the dashboard's [Backups page](dashboard.md#backups), where it applies at once. The page writes it to `[backup]` in `MemorAIse.toml` and leaves the rest of the file alone. You can also edit the file and restart the server:

```toml
[backup]
times = ["12:30", "23:00"]          # twice a day. [] turns it off
days = ["sunday"]                   # only on these days. [] is every day
keep_days = 30
folder = "/mnt/nas/MemorAIse"       # another disk, so that the copies survive the loss of this one
```

Make a folder of your own on the other disk and name that one. If the disk is away, the folder is too, and the dashboard warns the admin instead of filling the wrong disk. The copies hold every project's memory, and the GitHub tokens if you connected any, so keep them as private as the server.

The setup and `update.sh` also make a copy before each update, in the `backups` folder beside the database. Those are deleted after the same number of days, by the server when it makes its nightly copy and at the end of each update. The newest automatic copy and the newest one from before an update always stay. Copies that you made yourself, and those that a restore makes, are never deleted by themselves.

## Delete backups

The [Backups page](dashboard.md#backups) lists every backup, also those from before an update or a restore. Delete one with its trash can, or tick several. MemorAIse! asks first, and warns you if no other backup would be left. A deleted automatic backup isn't made again at once: the next one comes at the next time you set.

**Delete old backups** takes all that are older than the days you keep them, without waiting for the next nightly copy. The same ones always stay as in the nightly cleaning.

The server doesn't delete what you choose itself. It starts `delete-backup.sh`, from the program's folder, in a process of its own, so a slow disk or NAS doesn't hold it up. On Windows, MemorAIse! starts itself once more for this. If a file can't be deleted, its line says why. Only backups that MemorAIse! made are in the list. Other files in the same folder, links and databases in use are left out, so they can't be deleted there.

## Make or restore one yourself


```bash
~/MemorAIse/memoraise backup MemorAIse-$(date +%F).db     # safe while the server runs
~/MemorAIse/memoraise restore MemorAIse-2026-12-28.db     # checks the file, and keeps a copy of what it replaces
```

On Windows, the command is `~\MemorAIse\memoraise.cmd`. The data is one file, `MemorAIse.db`, in `~/.local/share/MemorAIse` or, on Windows, in `%LOCALAPPDATA%\MemorAIse`. Keep it on a local disk, not in Syncthing or on a network share. An answered save survives a crash of the server.
