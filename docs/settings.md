# Settings

Everything is in one file, `~/.config/MemorAIse/MemorAIse.toml`. On Windows it is `%APPDATA%\MemorAIse\MemorAIse.toml`. Restart the server after a change by running the setup again. On Linux and macOS, [setup can also change](install.md#change-the-settings) who reaches the server, the port, the backups and the database's place. Backups can be changed in the dashboard too, where they apply at once.

Projects, computers and people are not in this file. You manage them in the dashboard.

- `port` is one port (`7400`) or a range (`"7400-7410"`), of which the first free one is used. Agents keep the address in their project file, so prefer a fixed port.
- `database` is where the entries are. To move them, use the setup rather than this line, because it moves the database and its backups along and checks the copy.
- `embedding_url = ""` turns the embedding server off, `built_in_model = false` the built-in model, and `vectors = false` both. Search then goes by words only. Only equal texts count as duplicates, and there are no possible overlaps and no suggested topics.
- Setup writes `vectors`, `embedding_url` and `embedding_model` when you choose a model for search by meaning, number 7 in its list.
- After switching the embedding server to another model, change `embedding_model` too, so entries get new vectors.
- `host = "0.0.0.0"` accepts the local network, and `127.0.0.1` only this computer. Setup asks for it, or sets it with `--lan`.
- [Possible overlaps](how-it-works.md#possible-overlaps) need `embedding_model = "embeddinggemma"` or the built-in model.

A misspelled or missing setting stops the start with a message that names it.

## Compare with Lance

For testing, MemorAIse! can keep a second copy of all entries in [Lance](https://lancedb.com), so that you can compare its search with SQLite's on your own data. It is off by default. Add this to the file, or change it there, and restart the server:

```toml
[lance]
enabled = true
folder = "lance"
```

- The first start installs LanceDB, about 500 MB, and copies what you have. A project's Agent Memory page then has a tick box, **Compare with Lance**.
- SQLite still decides what is current, and agents never use the copy. If Lance fails, saving and searching go on, and the comparison says what is wrong.
- LanceDB has no version for Macs with an Intel processor.
- To get rid of it, set `enabled = false`, restart, and delete the `lance` folder. Nothing in it is needed.

[What I measured](how-it-works.md#sqlite-and-lance-compared)

## The whole file

```toml
# MemorAIse settings. Restart the server after a change.
# Projects and their tokens are not here: create them in the dashboard.

[server]
host = "127.0.0.1"          # "0.0.0.0" accepts the local network
port = 7400                 # one fixed port, or a range such as "7400-7410": the first free one is used

[storage]
database = "MemorAIse.db"   # setup puts it in your user data folder. To move it later, run the setup

[backup]                    # automatic copies of the database
times = ["03:00"]           # when, by this computer's clock. Twice a day: ["12:30", "23:00"]. Never: []
days = []                   # only on these days, such as ["sunday"]. [] = every day
keep_days = 5               # older copies are deleted, also those from before an update, but never the newest of each
folder = "backups"          # a relative path starts from the database's folder. For another disk or a NAS, give a folder on it
                            # that you made there, such as "/mnt/nas/MemorAIse": if the disk is away, you are warned

[work]                      # who is building what
claim_days = 3              # a claim without activity for this long expires, and others may take the work

[update]
repository = "https://github.com/andreamoro/MemorAIse.git"      # the git repository that update.sh gets new versions from

[text_model]                # Ministral 3 3B, which writes drafts and names in Reduce topics, and rewrites reasons. Setup asks for it
program = ""                # the llama.cpp program that runs it, such as "/usr/local/bin/llama-server". "" = none.
                            # The server then downloads the model once, 2.15 GB, to models/text in the program's folder

[lance]                     # for testing: a second copy of all entries in Lance, to compare its search with SQLite's
enabled = false             # true installs LanceDB at the next start, about 500 MB
folder = "lance"            # a relative path starts from the database's folder

[search]
vectors = true              # false = search by words only. Setup asks for it

# An OpenAI-compatible embeddings server, such as llama-server. "" = none. Setup asks for it.
embedding_url = ""
embedding_model = "embeddinggemma"   # a name for its model; change it when you switch models
embedding_timeout = 10      # seconds

# A small multilingual model that takes over when that server is off or down. Fetched once, 135 MB.
built_in_model = true
built_in_url = "https://huggingface.co/Xenova/multilingual-e5-small/resolve/761b726dd34fb83930e26aab4e9ac3899aa1fa78"
```
