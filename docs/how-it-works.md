# How it works

![Claude Code and Qwen Code on a laptop go through one connect.py, and Mistral Vibe on a desktop through another. Each sends its token to the MemorAIse! server. The browser signs in to the server. The server keeps everything in one SQLite file, and can use an embedding model](images/how-it-works.svg)

- **The server** is one Python program, `server.py`. It serves the agents over MCP, the dashboard, and the setup scripts for other computers.
- **All data is in one SQLite file.** Each project has its own tables for entries, search index, vectors and conflicts, so no project can read another's, and deleting one leaves the others alone.
- **The connector**, `connect.py`, runs beside each agent. It finds the project file, adds the token to each request, and runs the hooks.
- **The check after each tool costs next to nothing.** The hook runs after every tool, but asks the server at most every 30 seconds in a session. Otherwise it ends before it loads anything, in about 0.05 seconds. The server gets what the session has seen and the questions it asked, and answers with only what differs.
- **The token decides the project and the computer.** An agent can't name either itself.
- **A computer asks before it gets a token.** The connect command gets a secret and a code from the server. People compare the code, and only the secret collects the answer: a token for the project, and a key with which that computer later fetches files for other projects it may use. The server stores only hashes of tokens and keys. Requests are only in memory, so a restart means asking again.
- **Computers update themselves.** The answer to each hook has the server's version. If it is newer than the computer's, the hook starts `connect.py update` beside the agent. That asks for the files with a random number, and the server signs both with the hash of the computer's key (HMAC-SHA256). The files replace the old ones only if the signature is right. The new `connect.py` then goes through the connected folders.
- **The server knows which computers can't do that yet or failed.** `NEWS` in `connect.py` has a line for each release that needs the connect command again. The command tells the server how many lines it had. If some are missing, the server puts a message for the user into what the hooks give the agent. A test fails when `connect.py` or an agent's file changes, until somebody decided whether that needs a line.
- **A connector that is too old is refused.** `connect.py` sends its version with every request, and `OLDEST` in `server.py` is the oldest one that is accepted. The same test asks for that decision. Before 0.76.0 it sent none: then what its last update told the server counts. A refused one gets status 426 on `/mcp` and `/git`. Its hooks get only the server's version, with which it updates itself, and a message for the user. Updates, the connect command and questions that an agent asked still go through. A client that connects without `connect.py` isn't concerned.
- **A topic has one current entry.** The database enforces it. Replacing needs the id of the current version, so an agent with stale context can't overwrite a newer decision.
- **Nothing is deleted when it changes.** Replaced and retired entries stay in the history until the project is deleted.

## Tools for agents

| Tool | Does |
|---|---|
| `get_context` | The project brief, current decisions and known mistakes in full, plus an index of notes and the work that is going on. Can be limited to one area |
| `read` | One topic in full |
| `append` | Adds to the end of a topic's note, or starts one. Nothing is overwritten |
| `search` | Searches this project's entries, or only one area or kind |
| `save` | Adds a decision, note or mistake, or replaces one by id. Can name the GitHub issues it belongs to |
| `history` | Every version of a topic, who changed it and why |
| `retire` | Marks an entry as no longer valid, with a reason |
| `claim` | Takes a piece of work before it is built, or says who has it |
| `release` | Ends a claim of this computer, as finished or given up |
| `hold` | Puts work on hold with a reason, or lifts the hold, when the user says so |
| `questions` | The open questions, and on request the closed ones with their answers |
| `answer` | Passes on the user's answer to a question. It becomes the current decision on its topic |
| `propose` | Sends one thing that the agent already knew, when the user asks for it. It counts for nothing until a person keeps it in the dashboard |
| `suggest_order` | Says which open issues have to be built before which others, each with a reason. Only when the user asks for it, and the user accepts each one in the dashboard. |
| `import_memories` | Says how to bring in what the agent knew before, or refuses if this agent did it already in this project on this computer. Also gives the topics that other agents sent |
| `import_questions` | Brings in a list of open items. `connect.py` on that computer reads the file and sends it, and the server splits it without an AI |

`append` works on notes only. A decision is always replaced through `save`, so a topic never holds two decisions at once. Each append also keeps the previous version in history. An entry can have 8,000 characters.

## Open questions

No tool creates an open question by itself. What an agent sends with `propose` or `import_questions` waits until a person keeps it. Otherwise the agent marks it in its last message, in a line such as:

```text
Open question [database]: The crawl results need a database that runs without a server. Which one? (a) Use DuckDB for the crawl results, (b) Use Postgres for the crawl results. I recommend (a), and assume it until this is answered.
```

After each turn, Claude Code and Qwen Code give the hook that message as `last_assistant_message`, and Vibe as `response_text`. `connect.py` looks for such lines outside code blocks and sends them to the server, with up to 3,000 characters of the text around them, so that you can read what the question was about. A message without such a line is never sent. If the server is away, it keeps them on that computer and sends them with a later message or session.

A topic has at most one open question, as it gets one decision. Asked again in other words, it is still the same question, and the earlier words stay with it. If only the sentences on what the agent recommends or assumes differ, nothing but the time is kept. The rest has to be the same letter by letter. That is checked when a question arrives, also against those on other topics, and at each start for older ones. A question of fewer than 8 words, or one that doesn't say what it is about, is only compared within its topic. A question that was answered stays closed if it comes again in the same words, or in those of an earlier version, as long as its decision or what replaced it is current. The hook then gives the agent the answer before it finishes. Numbers after the topic, as in `[database] #12:`, are the GitHub issues it belongs to. Any new decision on the topic closes it, whether it came through `answer`, `save` or the dashboard.

**Whether a question brings its context** is judged by its words, without a model: an option such as "Yes", or words such as "that list" or "this one" that point to something outside the question. The agent is then asked once per topic to write it again. With made-up questions, this caught 26 of 27 without context, and 2 of 132 that were fine. I added words after seeing what it missed, 5 of the last 15, so expect it to miss more of yours. A question from before 0.71.0 gets a button instead, which puts the request into the next agent's start or message.

**When the text model writes the decision** from a question and a short option, I judged 21 of 23 tries right. The other 2 came in the wrong language, and the model is now told which one to use. You read the text before it is saved.

## Claims and branches

The server decides on claims in one database transaction, so of several computers that ask at the same moment exactly one gets it. A claim belongs to a computer, an agent and a folder. Issue numbers count per repository, which is recognised by `owner/name` in the address of `origin`, whether it is fetched over HTTPS or SSH.

`connect.py` reads the branches with git, without fetching anything: up to 50 branches with a commit in the last 90 days, and each one that is open in a worktree. A branch counts as finished when it is merged into the main branch, or when it was deleted on the remote, as GitHub does after a merge. The second shows only after `git fetch --prune`.

## Issues from GitHub

The server asks GitHub's REST API for the open issues of each connected repository, 100 at a time and at most 1,000 with pull requests, and keeps the last list in its database. The browser and the agents never talk to GitHub. The titles are shown only in the dashboard and not given to agents, because on a public repository anybody can write them. The token is sent only to `api.github.com`, also when GitHub redirects after a repository was renamed.

The server writes to GitHub only if the admin chose so, and then only the label for on hold: `POST /repos/…/labels` creates it once, and `POST` or `DELETE /repos/…/issues/…/labels` sets it or takes it off. Each hold remembers whether MemorAIse! set the label, so a label of somebody else is never taken off. GitHub doesn't tell what a token may do. To find out, the server asks `POST /repos/…/labels` for a label without the name that GitHub requires. That creates nothing: the answer is 422 if the token may write, and 403 or 404 if it may not. The result is only kept in memory. What fails is tried again after the next check.

Every five minutes the server reads the open issues again. All issues are read once GitHub is connected. After that, one more request gives those that changed since the last time, also the closed ones. Only if an issue is gone without being closed, because it was deleted or moved, or when somebody chooses **Check GitHub now**, are all read again. That is how the decision tree knows whether an issue is open or closed. If GitHub can't be reached, the last known states stay, and the page says so. An issue is suggested for a decision or an open question if the text names it, or if both share at least two words that few others have. The titles of its branches and of the commits that fixed it count as its words. No embedding model is used for this, because no limit for it has been measured yet.

An entry or a question holds only issue numbers. They count for the connected repository. If none is connected, they count for the one that all computers report.

## Work on hold

A dependency is a row with two topics, and the version of the one that comes first at the time somebody last looked. Because it goes by topic, new versions keep it, and a renamed or merged decision takes it along. When that version isn't the current one any more, the decision has to be checked again. `save` takes `depends_on`, `get_context` gives `waits_for` and `check_again`, and a circle is refused. For what blocks an issue on GitHub, the server asks once for each open issue of a decision at every check.

Suggested dependencies are worked out each time the page is drawn, from the texts, from the issue numbers after words such as "blocked by" in the text of an issue, and from what agents said with `suggest_order`. Of the issues' texts, which anybody can write on a public repository, only the numbers are kept. What agents say goes by issue and is in the table `issue_order`, so it still fits when a decision gets another topic. A new call replaces what the same agent on the same computer said before. The table `suggested` holds just what somebody left out.

A hold is a row in the database, with the issue or a title, the reason, and who set and lifted it. It is no entry, so it needs no new version of a decision. `claim` looks for a hold first, in the same transaction, and `take_over` doesn't change its answer. It compares the issue's number, the numbers of the branch that is named, and the title. `get_context` lists the holds as `on_hold`. The word "on hold" in an entry never blocks anything by itself: it is only shown to people as something to confirm.

## The dashboard

The server builds every page and window with [htpy](https://htpy.dev), and the browser puts them in place. The files are in the folder `dashboard`:

| File | What it holds |
|---|---|
| `parts.py` | What pages are made of, each written once: buttons, forms, windows, dropdowns, lists, entries, charts |
| `pages.py` | The pages and windows, made of those parts. It gets its data from the same actions that check what a person may see |
| `dashboard.js` | Fetches pages and makes them respond. It holds no page of its own |
| `editor.js` | The editor for the project brief, and Markdown, also for the help |
| `style.css`, `icons.json` | The look, with the font, and the icons |

`parts.py` and `pages.py` only turn values into HTML. So a server in another language needs its own version of these two, and can use the other files as they are.

The help is the `docs` folder. The server sends a page as Markdown, and `editor.js` turns it into elements in the browser, without a library. Only the help can have tables, pictures and links to other pages. In a project brief they stay as they were written, because agents write there too. A new page appears once it is in the table of `docs/README.md` and in the lists of files in `setup.sh` and `setup.ps1`. Setup finds the pictures by itself.

## Search

Search works by meaning and by words, in many languages, so an Italian question finds an English entry. `sqlite-vec` compares the vectors inside SQLite.

The vectors come from one of two models:

1. **An embedding server**, such as `llama-server`, when one answers at `embedding_url`. It gives the best results. [Setup](install.md) can install llama.cpp with EmbeddingGemma for you. To run it yourself, for example on another computer:

   ```bash
   llama-server -hf unsloth/embeddinggemma-300m-GGUF:BF16 --embedding -b 2048 -ub 2048 --host 127.0.0.1 --port 8081
   ```

   Without `-b 2048 -ub 2048`, only the beginning of a long entry counts.
2. **The built-in model**, [multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small), when that server is off or down. It is fetched once and runs in ONNX Runtime.

MemorAIse! switches between them by itself, within half a minute. Each entry keeps a vector for both models, because vectors of different models can't be compared, so nothing has to be converted when it switches.

On a small test of 31 English and Italian questions over 12 entries, the right entry came first 28 times with EmbeddingGemma and 21 times with the built-in model, and in the first three 31 and 27 times.

The same 12 questions in four languages, over those entries and over French and German translations of them. The numbers say how often the right entry came first, and in brackets how often it was in the first three:

| Entries in | Model | English | Italian | French | German |
|---|---|---|---|---|---|
| English* | built-in | see above | 9 (11) | 10 (11) | 11 (12) |
| | EmbeddingGemma | see above | 11 (12) | 11 (12) | 11 (12) |
| French | built-in | 10 (11) | 10 (10) | 10 (11) | 8 (11) |
| | EmbeddingGemma | 11 (12) | 11 (12) | 11 (12) | 11 (12) |
| German | built-in | 10 (12) | 8 (10) | 9 (11) | 10 (12) |
| | EmbeddingGemma | 12 (12) | 12 (12) | 12 (12) | 12 (12) |

\* One of the 12 is in Italian. The English questions there were 19 others: 12 (16) with the built-in model and 17 (19) with EmbeddingGemma.

## Possible overlaps

After a decision is saved, the server compares it with the project's other current decisions. Those that may be about the same thing appear on the [Conflicts page](dashboard.md#conflicts). This runs in the background, so saving doesn't wait for it. Notes and mistakes are not compared.

Long rules of one project look alike as a whole, whatever they are about. So the server takes the five decisions that are nearest, and compares them sentence by sentence, also the parts of a sentence between colons and semicolons. Two are a pair if their nearest sentences are close, and the whole texts are closer than is usual in the project. The usual distance counts as five decisions more, so that it also works in a small project. Very short ones, and those that stand in three or more other decisions, don't count. SQLite measures all distances.

In numbers, the distance of the two sentences, plus how much the whole texts differ from the usual, must be at most 0.11 with EmbeddingGemma. With the built-in model the second part counts twice, and the limit is 0.015. With another model in the embedding server, the built-in model does the comparing.

Tested on five made-up projects. Three were used to choose the limits. "Found" are decisions that contradict or repeat another one. "Before" is the rule up to 0.71, which compared only the whole texts:

| Model | | Three projects used to choose the limits | | Two others | |
|---|---|---|---|---|---|
| | | Found | False alarms | Found | False alarms |
| EmbeddingGemma | now | 24 of 35 | 0 | 16 of 18 | 1 |
| | before | 23 of 35 | 15 | 16 of 18 | 5 |
| Built-in | now | 17 of 35 | 0 | 10 of 18 | 1 |
| | before | 19 of 35 | 9 | 12 of 18 | 4 |

One of them has 27 long rules, like those of a CLAUDE.md. There EmbeddingGemma found 5 of 7 with no false alarm, and before 2 with 12. The built-in model finds fewer overlaps than before, for far fewer false alarms. What you stored can give other numbers.

If you keep two decisions, that holds as long as the two sentences stay. An edit elsewhere in the text doesn't bring them back. A card has at most 6 decisions. What would make it larger comes once that card is settled.

Agents are also shown up to three related entries whenever they save, whatever the distance.

## Topics that could be one

[Reduce topics](dashboard.md#reduce-topics) compares the topic and the text of every current entry with the same vectors. Two can be one topic up to a distance of 0.28 with EmbeddingGemma, and 0.11 with the built-in model. SQLite measures all distances. A group holds only entries that are all near each other, so a chain of small steps can't join two different subjects.

That alone isn't enough. Texts that all name one program and its files look alike to the models, whatever they are about. So two topics must also be very near each other, up to 0.17 with EmbeddingGemma and 0.07 with the built-in model. Or they must be nearer to each other than they usually are to the project's other topics, by 0.16 or 0.06 on average.

The model only finds the groups. It can't write, so the suggested name is the word that all the topics share, or else the shortest topic. You write the text, or a [text model](#drafts-by-a-text-model) does it.

Tested with both models on three made-up projects of 38, 38 and 34 topics, each with 11 subjects that stood under two or three topics. The third was written after the limits were set:

| Model | Subjects found | Wrong groups | Topics left if every suggested group is merged |
|---|---|---|---|
| EmbeddingGemma | 30 of 33 | 0 of 30 | 27, 28 and 24 |
| Built-in | 30 of 33 | 0 of 30 | 26, 29 and 24 |

A fourth made-up project has 28 long entries in the style of agents' memories, which all name the same program. Six of its subjects stood under two topics. EmbeddingGemma found 5 of them, with no wrong group. Without the second rule it found all 6, but 5 of its 8 groups were wrong. The built-in model found 4, also with no wrong group. A fifth has 10 mistakes from one user interface, each about something else except two. There, and mixed with other topics, neither model put different mistakes together, while without the second rule both did. The second rule was chosen on all these projects, so others may do a little worse. In a project of fewer than about 5 topics it finds less, because there is little to compare with.

A second, wider limit, 0.35, finds topics that could share an area. The two must also be nearer to each other than they usually are to the project's other topics, by 0.05 on average. Without that, nearly all topics of a small project seem related. It was tuned on the three projects above and three small ones of 10 and 11 longer entries. In the small ones, 8 of 9 groups held topics of one part of the project, and 4 of 11 before that rule. In the larger ones, it was 12 of 18 groups. In the others, most topics fitted. Topics can also look alike only because they repeat the name of a computer or some issue numbers. So a group is shown only if one of the 28 common names below is among the four nearest to each of its topics. That left out two wrong groups of those 27 and no right one. In two more made-up projects, written afterwards and full of such names, 3 of 7 groups were right without this rule and 3 of 5 with it. It works only with EmbeddingGemma: the built-in model mixed unrelated topics, so it suggests none.

The name for such an area is not written by that model either. The model compares the group with the areas you have and with a fixed list of 28 common names, such as `storage`, `testing` or `payments`. A name fits if the group is clearly nearer to it than the project's topics usually are. The best one is suggested, and none if nothing fits well enough. If you already use another name for it, such as `ui` for `interface`, yours is taken. In the six made-up projects, 18 of 27 groups got a name, and 16 of those names fitted in my judgement.

### Drafts by a text model

The optional text model is Ministral 3 3B, compressed to 2.15 GB (Q4_K_M). `server.py` starts it with llama.cpp when there is something to write: when you open **Topics** and a suggestion has no text yet, open **Clearer texts**, or choose **Rewrite clearly** or **Write one clear text**. It stops it about a minute after the last one. Only this computer can reach it. Texts are kept with the project until one of their topics changes.

It is asked first if the texts contradict each other, and writes a text only if it says no. MemorAIse! then checks, without the model, that every number, date, issue, file, address and name such as SQLite is still there, and that no other came in. If not, the model tries once more with the list of what is wrong, and the better of the two texts stays. What is still missing or new is listed above the buttons.

The reasons aren't rewritten by the model: in 1 of 11 tries it said something else. MemorAIse! puts them together itself, each sentence once and the files where they were found at the end.

For a topic that stands alone, it has one try to split long sentences and use plainer words. MemorAIse! then drops the result without showing it, if one of these is true:
- A number, date, file or name is missing or new.
- A word such as "not", "only" or "must" is missing or new, or what stands around a "because" or an "unless" changed.
- More than 1 in 10 words is missing, or more than 1 in 12 is new.
- The longest sentence isn't at least a fifth shorter.

**Rewrite clearly** in an edit window uses the same instructions, but shows the result even if a check fails, with what failed. I tried 41 notes: 8 passed all checks, and 1 came back as it was. Most of the others were usable. About 1 in 4 lost a detail or said something slightly different, such as "must" where the note had no rule, so compare them. 4 of 5 questions came back as an answer, so questions are refused.

It writes a name for an area only where none of the common names fits well enough.

What I measured, with made-up projects in English and Italian, judged by me:

| | Result |
|---|---|
| Texts for 18 groups of long entries, in English, Italian and Spanish | 16 kept everything, 2 lost a "because", none changed a rule. 7 of the 18 were used to write the instructions, and 1 to improve the check |
| Clearer texts for 53 topics with long sentences | 13 were suggested. None changed a rule, and 3 lost or added a small word such as "by default". The other 40 got no suggestion. 35 of the 53 were also used to make the rules |
| Contradictions noticed by the question before a draft | 9 of 12, with 4 false alarms in 59 groups without one |
| Groups of related topics with a fitting name | about 22 of 27, and 16 without the text model |
| Reasons for dropping something, 90 short ones, half in English and half in Italian | 82 kept their meaning, 4 were changed or lost a part, 4 were refused by the check below |
| Time, on 4 processor cores without a graphics card | 4 to 6 seconds for a text, 1 for a name, 2 for a reason |
| Memory while it writes | about 3 GB, and up to 2 GB more that other programs can take back |

So expect that some drafts are wrong, and compare each with the old texts.

A rewritten reason is refused if a number is missing or new, or if it shares less than a third of its words with yours, as a translation does. Your words then stay. 60 of the 90 reasons were also used to improve the instructions, so new ones may do a little worse.

## Imported items that say the same

**Remove the duplicates** compares the texts of one topic sentence by sentence. The longest text stays. A sentence of another text is added unless the longest one has a sentence, a part of one, or two in a row that are near enough in meaning. The distance is worked out by sqlite-vec from the vectors of the search model.

What a search found is in the table `doubles`, with a fingerprint of every item that was compared, so that a later change is noticed. The vectors of the texts and their sentences are in the table `compared`. The next search takes them from there and puts the groups together afresh. Those of texts that no longer wait are deleted then.

Items with different topics belong together if two of their sentences, or the whole texts, are near enough. The group is ticked only if one text says a sentence of another.

A search model hardly sees a different number or a "not". So a sentence also counts as a possible contradiction if it is near another one but has another number than that one, another name in the same place, a "not" that the other lacks, an opposite such as before and after, the same words the other way round beside a word such as "than", or one spot that was changed. Then both sentences stay in the text, marked.

Measured on texts that Claude wrote for this, not on a real project:

| | EmbeddingGemma | Built-in model |
|---|---|---|
| A short text and a long one: sentences that the long one says already, and that were left out | 47 of 61 | 40 of 61 |
| Sentences that only the short text has, and that were added | 6 of 6 | 6 of 6 |
| Contradictions that were marked. The others stay in the text without a mark | 5 of 6 | 4 of 6 |
| Two single sentences that mean the same: one stays | 62 of 80 | 56 of 80 |
| Two single sentences that mean something else: one was left out by mistake | 3 of 113 | 3 of 113 |
| Two texts under different topics that share a rule: they are in one group | 39 of 45 | 37 of 45 |
| Two texts under different topics about something else: they were put together by mistake | 0 of 1,642 | 0 of 1,642 |

So the usual mistake is a sentence that is there twice in other words. What was left out is in Dropped imports.

## SQLite and Lance compared

With `[lance]` [enabled](settings.md#compare-with-lance), `server.py` starts `lance_copy.py` beside it. It reads the SQLite file, copies what changed to Lance within a second or so, and answers searches. Both get the same vectors and combine words and meaning in the same way, so differences come from the databases.

On my test entries, 151 questions with each of the two models gave the same ten entries in the same order every time. The right entry came first equally often: 142 times with EmbeddingGemma and 117 times with the built-in model.

Time and size on one Linux computer, with made-up entries and made-up vectors of EmbeddingGemma's length. Times are the middle of 31 searches:

| Entries | SQLite | Lance | Disk, SQLite | Disk, Lance | Extra memory for Lance |
|---|---|---|---|---|---|
| 1,000 | 4 ms | 10 ms | 5 MB | 9 MB | about 300 MB |
| 10,000 | 25 ms | 27 ms | 45 MB | 80 MB | about 760 MB |

Lance also keeps older versions of its files for a short time, which is part of its size. Both looked at every vector. Lance can build a vector index for much larger collections, which I didn't test.

## Tests

```bash
uv run server.py get-model     # once, for the test of the built-in model
uv run test_server.py
```
