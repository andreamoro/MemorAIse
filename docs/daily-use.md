# Daily use

You work with your agent as before. It reads the project's memory and adds to it by itself. You look in when a decision needs you.

## What an entry is

An entry is about one topic, such as `database`, and has one of three kinds:

| Kind | Holds | When it changes |
|---|---|---|
| Decision | What was decided, and why | A new one replaces it, and the old one stays in the history |
| Note | Facts that grow, such as findings | Text is added at the end, or a new version replaces it |
| Mistake | What went wrong, how it shows, and what to do instead | As a decision |

**Mistakes.** Agents get mistakes when a session starts, so that none of them repeats what another already ran into. They save one once they know a fix that works, and don't ask you first. When there are more than fit, they are told to search the mistakes before a task.

**Areas.** The kind says what an entry is, and the area says what it is about. An entry can belong to an area, a part of the project such as `frontend` or `infrastructure`. Agents choose it when they save, and you can change it in the dashboard. If your project's folder has a subfolder for each part, [each can be an area by itself](connect-agents.md#a-folder-with-subfolders). An agent that asks for one area gets its entries and those without an area, because those apply everywhere. When a project has more decisions than fit at the start of a session, agents are told to load the area they are going to work on.

**Status.** Every entry is `current`, `replaced` or `retired`. The database works this out itself as soon as an entry is replaced, or retired with a reason, so it can't be set by hand. Agents see it, and get only current entries unless they ask for old ones.

**Who wrote it.** Every entry keeps its computer, the agent with its version, and the AI model. Open an entry to see them. The computer comes from the token, so an agent can't change it. The rest is what the agent's program reports. MemorAIse! never asks the AI, because models often get their own name wrong, and shows "unknown" if it can't be sure. After you switch models in an open session, Qwen Code reports the new one at your next message, Claude Code after its next answer, and Vibe only in a new session.

## The project brief

In a project's **Settings** you can write in a few lines what the project is, its goal and where it stands, in up to 1,500 characters. The editor has buttons for bold, italic, headings, lists and links, and text that you paste keeps that formatting. The brief is stored as Markdown, and the agents get that Markdown. Every agent gets it first, when a session starts and from `get_context`. Agents can't change it, so it stays in your words. If it differs from a current decision, the decision counts. Earlier versions stay in its history.

![Writing the project brief](images/edit-brief.png)

## What the agents do by themselves

Connecting also sets up four hooks in each agent you chose. They work the same in every agent, and only in folders with a project file.

- **When a session starts,** the agent gets the project brief, the current decisions, the known mistakes, and the rules for using them, in that order. Nothing has to be written in `AGENTS.md` or `CLAUDE.md`.
- **At each message you send,** it checks whether another computer, agent or person changed something since. If so, the agent gets only what changed. If not, nothing is added. A server that doesn't answer within 2 seconds never holds up a message, and is then left alone for a minute.
- **While the agent works,** it checks the same after a tool it used, at most every half a minute. So it doesn't go on with something you decided differently meanwhile. If nothing changed, nothing is added.
- **When the agent finishes** with a question that a decision depends on, the question is kept. [More on that](#questions-you-havent-answered)
- **When the agent finishes** and files changed, but nothing was saved, it is asked once to save what you decided and what went wrong. It is asked at most every ten minutes, and only in git repositories.
- **After a pull request is merged,** the next session that starts with the merge in its git history is asked to save a short summary as the note `pr-<number>`. Only pull requests merged after the project file was put there count.

Agents still judge what counts as a decision. The Agent activity page shows what they saved.

## Questions you haven't answered

An unanswered question is a decision that is missing. The next agent doesn't know that it was asked, so it guesses. That is why MemorAIse! keeps these questions.

- **Asking.** An agent that needs a decision from you ends its answer with a line such as `Open question [database]: The crawl results need a database that runs without a server. Which one? (a) Use DuckDB for the crawl results, (b) Use Postgres for the crawl results. I recommend (a).` From then on the question is open on every computer. Only questions whose answer still guides somebody in a month are kept. With `[database] #12`, the question belongs to GitHub issue 12.
- **With its context.** A question has to say what it is about, and each option is written as the decision that is saved if you pick it. If a question only says something like "Should I sort that list by date? (a) Yes", the agent is asked once to write it again before it finishes.
- **What isn't kept.** Questions about one step of the work, such as "Should I correct the two spelling mistakes before it goes live?" or "Shall I merge this now?". Agents are told to ask those without that line. If one arrives anyway, the server closes it at once. It looks only at the words, so it misses some.
- **Answering.** Reply in the chat as usual, or later in any other agent of the project: "What is still open?", then "Use DuckDB for question 4". The agent writes the decision so that it makes sense without the question. A bare "yes" is refused. You can also answer on the [Questions page](dashboard.md#questions). Your answer becomes the current decision on that topic, in Agent Memory, for all agents of the project.
- **Asked again.** The same question stays one, and a small label says how often it was asked, such as "Asked 3 times". What counts is the question with its options. What the agent recommends, or assumes until you answer, can differ. If you answered it already, it stays closed, and the agent hears your answer at once.
- **When the agents hear it.** One that is working hears it usually within a minute, or when the tool it is running ends. If it asked the question itself, it hears it at the latest before it finishes, and is told to check what it did since it asked and to put right what doesn't fit. One that is waiting for you hears it with your next message, and a new session when it starts.
- **When answers differ.** If it was already answered differently on another computer, or a current decision says something else, nothing is overwritten. The agent shows you both, and they wait on the [Conflicts page](dashboard.md#conflicts).
- **Bringing in older ones.** The dashboard imports questions from [a file such as open-items.md](dashboard.md#questions), or from [what an agent has kept itself](dashboard.md#agent-memory).
- **An answer that is over with the work.** If you answer such a question in the chat, the agent closes it, and no decision is saved.
- **Dropping.** On the Questions page you can close a question that no longer matters, with a reason. Those that are [probably over](dashboard.md#questions) stand together, so that you can drop them in one step.

**What it can't do:**

- The agent decides which questions matter, and has to mark them. If its answer ends with a question it didn't mark, it is asked once to check, at most every ten minutes in a session. You then see the agent add a line. A question in the middle of an answer that isn't marked is missed.
- Whether a question brings its context is judged by its words only. A few without context are missed, and now and then an agent is asked again for nothing.
- If you interrupt an agent, or close it while it works, nothing is kept from that turn. The same goes for a choice that the agent offers as a menu, if you cancel it.
- An answer in the dashboard doesn't wake up an agent that is waiting for you. Write it a message, such as "go on".
- A subagent doesn't check by itself. The agent that started it does.
- Whether your next message answers the question, only the agent can tell. It is reminded of the question once, with that message.

## When two agents disagree

To change a decision, an agent must name the version it replaces. If another computer changed it meanwhile, nothing is overwritten. The agent gets the newer decision back and asks you, and the rejected version waits on the [Conflicts page](dashboard.md#conflicts). When three or more agents want something different, all their versions wait there in one card, and one choice settles them.

Two decisions under different topics can also be about the same thing. Both are saved, and they wait on the same page as a possible overlap. You choose for each if it stays, is merged or is retired.

## When two computers could build the same

**Claims.** Before an agent builds a feature or a fix, it claims the work, with the number of the GitHub issue if there is one. The server gives out one claim for each piece of work. A second computer is told who has it and on which branch, and its agent asks you before it goes on. If you want it built there anyway, say so, and the agent takes the claim over.

**Branches.** Git shows work that nobody claimed. When a session starts and after every turn, each computer reports its branches, worktrees and uncommitted files, also those it hasn't pushed. MemorAIse! finds issue numbers in branch names such as `12-login` or `fix/12`, and otherwise in commit messages such as `Add the form (#12)`. So an agent that wants to start on issue 12 is also stopped when:

- another computer has an unmerged branch for it
- a merged commit says `Fixes #12`, which this computer may not have fetched yet

A report holds names, numbers, times and commit titles. It never holds code, or the address of the repository with a password in it.

**Work on hold.** Tell an agent to put an issue on hold, or do it in the [dashboard](dashboard.md#on-hold). Then no computer gets a claim on it until you lift the hold, and every agent knows the reason.

**When a claim ends.** The agent releases it, or its branch or fix is merged, or you choose **Done** or **Release** on the [Work page](dashboard.md#work). After 3 days without activity in its branch or folder it expires, and others may take the work. [Settings](settings.md) changes the number of days.

**Questions and decisions belong to issues.** What an agent decides or asks while its computer has issue 12 claimed belongs to issue 12, unless the agent names another. An answer belongs to the issue of its question, and a new version of a decision to those of the old one. You can change it in the dashboard. The [Work page](dashboard.md#work) shows them below each issue.

**What it can't do:**

- An agent has to make the claim. It is told to at the start of every session, but it can still forget. Then the other computer finds out only once the first one has reported a branch that names the issue.
- Without an issue number, only the same title is recognised. For a different one, the agent gets the list of what others are building and is told to ask you if one could be the same. So work from issues where you can.
- A computer's branches are only as fresh as its last report, and one that is away reports nothing. The Work page shows when each last did.
- Git doesn't hold the issues themselves. To see those that nobody has started, [connect GitHub](dashboard.md#connect-github).

## Manage memories from the console

**Inside an agent**, type:

| Command | What it does |
| --- | --- |
| `/add-memory Use DuckDB, because it needs no server` | saves what you write. The agent picks the topic and whether it is a decision, a note or a mistake |
| `/list-memories` or `/list-memories database` | lists the memories with their ids and ends with a TO DO of what waits for you in the dashboard, or searches them |
| `/remove-memory 12 We dropped the queue` | retires number 12, with your reason. It stays in the history |
| `/import-memories` | brings in what the agent knew before: its own memory of the project and its instruction files. You choose in the dashboard what to keep |
| `/import-questions open-items.md` | brings in a list of open items that you kept in a file. Without a name, it shows the files that look like one and asks |

Each agent imports its memories **once** in a project on each computer, because each has a memory of its own: after Claude Code you can still do it in Qwen Code. A second time in the same agent, the server says when it was done, and sends nothing. If something was left out, ask the agent to do it again. An agent gets the topics that others sent before and that still wait, so that it leaves them out, and the same text [never comes in twice](faq.md#can-i-import-the-same-thing-twice), whoever sends it. A file can come again at any time. The [connect command](connect-agents.md) names the agents that still have to do it.

`/import-questions` sends the file as it is to your server, and the agent doesn't have to read it. It takes only text files in the project's folder, no hidden ones. For a file from elsewhere, use [Import from a file](dashboard.md#imported-items) in the dashboard.

**In a terminal**, without any AI, run `memoraise` in the project's folder. It opens a panel to browse, filter, read, add, replace and remove memories.

![The memoraise panel in a terminal](images/terminal-panel.png)

The single commands work too:

```bash
memoraise list
memoraise list database
memoraise add database "Use DuckDB" --decision --why "needs no server" --area storage
memoraise add duckdb-file-locked "Two crawls at once fail with: database is locked. Open one file per crawl." --mistake
memoraise remove 12 --why "We dropped the queue"
memoraise import open-items.md
```

Connecting puts `memoraise` in `~/.local/bin`, and says so if that folder is not in your PATH.
