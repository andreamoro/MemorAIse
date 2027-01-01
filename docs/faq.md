# Frequently asked questions

If something shows an error or doesn't start, look at [When something is wrong](troubleshooting.md).

## I answered a question in the dashboard. Does the agent know?

Yes. The answer is a decision in Agent Memory from then on, and every agent of the project gets it.

- **An agent that is working** hears it usually within a minute. If it went on with an assumption, it is told to check what it did since it asked, and to put right what doesn't fit.
- **An agent that waits for you** hears it with your next message. The dashboard can't wake it up, so write "go on".
- **A new session** gets it when it starts.

If an open agent hears it only at your next message, its computer still has the older hooks. The agent then tells you which command to run.

## Where does my answer to a question go?

Into **Agent Memory**, as the current decision on the topic of the question. The text in the field **Decision** is saved exactly as it stands there, and the page then shows a link to it. The question moves to **Closed**.

## I answered a question, and it is open again. Why?

Up to 0.74.0 this happened when an agent asked it again in the same words under another topic, in words that it had before your answer, or after its decision was merged into another topic. Since 0.75.0 it stays closed then, and the agent hears your answer. The update also closes those that are open again already: they are under **Closed**, with the topic of the answer. Your first answer was never lost: it is in **Agent Memory**.

Two cases are left, on purpose:

- **Other words.** They may ask something else, so the question is listed, with your earlier answer's day and the current decision. Choose **The current decision answers it** if it does.
- **The decision was retired.** Then nothing answers the question any more.

On **Work**, a question also stays while two different answers wait for your choice on **Conflicts**. The line says so and leads there.

## A question doesn't say what it is about. What can I do?

Choose **Ask an agent to explain it**. The next agent that starts in the project or gets a message from you looks it up in the code and the issues, and asks it again with its context. Then answer it. If you know what it was about, write the decision in your own words, and if it no longer matters, choose **Drop**.

Up to 0.70.0, agents weren't asked for the context, so old questions often lack it. New ones bring it. If one doesn't, the agent is asked once to write it again.

## Why are there questions about small steps that are long over?

Up to 0.66.0, agents could mark any question, also one such as "Should I correct the two spelling mistakes before it goes live?". Now they are told to mark only what still guides somebody in a month, and the server closes the others when they arrive.

The old ones stand together on **Questions**, under **Probably over** in the menu on the left. Look at them once and choose **Drop**. If one was dropped by mistake, it is under **Closed**, with **Open again**.

If the project is connected to GitHub, a question also goes by itself once all its issues are closed there. It stands under **Closed** with the reason. To keep one anyway, give it a star.

## Why does my agent not show all the commands?

An agent has five: `/list-memories`, `/import-memories`, `/import-questions`, `/add-memory` and `/remove-memory`. If some are missing, such as the two that import, the agent was connected by an older version. Since 0.67.0 a computer updates itself. If it is older, or an agent was never connected there, run the connect command once:

1. In the dashboard, open **Access** and choose **Missing an agent?** beside the computer.
2. Choose the agent. Copy the command, and run it on that computer, in the project's folder. It updates that agent and leaves the others as they are. In a folder without a project it offers the folders that have one.
3. If the agent is open, restart it.

Once per computer is enough, because the commands are the same in all its projects. [What each command does](daily-use.md#manage-memories-from-the-console)

## Why is one agent not connected, although the others are?

The connect command shows a red ✗ and the reason on that agent's line. Often the agent's settings file in the project, such as `.claude/settings.local.json`, is read-only, so that nothing can be added to it. The command then offers to make it writable: answer yes, and it connects the agent. If you made the file read-only on purpose, answer no, and nothing changes.

To do it by hand, run these two in the project's folder, with your server's address for `HOST` and the agent's name at the end:

```bash
chmod u+w .claude/settings.local.json
curl -fsSL http://HOST:7400/setup.sh | bash -s -- connect claude
```

## What are the empty read-only files in my .claude folder?

Files of 0 bytes such as `agents`, `hooks`, `skills` or `settings.json` don't come from MemorAIse!, and don't disturb it. They look like leftovers of Claude Code's sandbox on Linux, which is a known problem there. You can delete the empty ones while Claude Code is closed. Keep every file that has something in it.

## Why does the connect command show a code on a computer that is connected already?

Because the folder is new, not the computer. A computer may use only the projects that you allowed, so you confirm once which project the folder belongs to. For a new project, you can create it in the same window. If the computer may use the project already, there is no code.

If you didn't expect a new folder, you are probably in the wrong one. The command says that the folder has no project yet, and lists the folders on that computer that have one. Type the number of the right one. [More on that](connect-agents.md#add-or-update-an-agent-on-a-connected-computer)

## Can several agents write at the same time?

Yes, also from different computers. Agents never write to the database themselves. They ask the server, which does one write after the other, so nothing gets mixed up or lost.

If two agents change the same topic, the first one wins. The second is told what the decision is now, and its version waits on the [Conflicts page](dashboard.md#conflicts) until you choose. [More on that](daily-use.md#when-two-agents-disagree)

## When do I have to run the connect command again?

After an update of the server, the connected folders are brought up to date by themselves: setup does it on the server's own computer, and every other computer does it when an agent opens there or gets a message. You run the command only if your agent asks you to. Once in any connected folder is enough, because it updates the others on that computer too. The agent asks if:

- the computer still has 0.66.0 or older, which can't update itself
- it was connected with a downloaded file, and never with a code
- the automatic update failed. The reason is in `~/.local/share/MemorAIse/state/update-error.txt`

Also if the server's address or port changed, and if an agent misses something that this help describes. Running it once too often does no harm: it then says that all is up to date.

## Why does my agent say that it is too old?

Its connector on that computer is from a version that the server no longer accepts, so it can't read or save anything. Run the command that the agent shows, once in any connected folder on that computer. If the agent still says so, restart it. Then ask it to save again what it couldn't save. Questions that it asked you in the meantime are on the Questions page. [More on that](connect-agents.md#updates-reach-the-folders-by-themselves)

## What is the difference between a topic and an area?

A **topic** is one subject, such as `database`, and has only one current entry. A new decision on it replaces the old one. An **area** is a part of the project, such as `storage`, and holds as many topics as you like. It works like a folder: moving a topic to another area changes nothing in what it says. An entry without an area applies to the whole project. [More on areas](daily-use.md#what-an-entry-is)

## What does each import bring in?

The difference is where it comes from:

- **A list you kept**, such as `open-items.md` or `TODO.md`: use **Import from a file**, or `/import-questions` in an agent.
- **What an agent remembers** of the project, in its own memory and its instruction files: use `/import-memories` in that agent, once per agent on each computer.

Both can hold questions, decisions, notes and mistakes. Everything waits on **Questions** until you choose. What you keep becomes a question, or an entry in **Agent Memory**. Both are in the project's Settings, under **Import**. [More on imported items](dashboard.md#imported-items)

## Why is the same topic there several times after an import?

Because several agents sent it. `CLAUDE.md` and similar files are in the repository, so each agent on each computer reads the same one and writes it down in its own words. MemorAIse! recognises the same text, but not the same fact in other words.

The items stand side by side on **Questions**, under **Duplicates**, with a line that says where they came from. Choose **Remove the duplicates** to settle them all at once: one text of each topic stays, with everything that the others say. The list is stored, so you can settle a few now and the rest another day. [More on that](dashboard.md#the-same-topic-from-several-agents)

Since 0.61.0 an agent skips such a file if another agent imported it before and it hasn't changed. A computer with an older version needs the connect command once for this.

## Can I import the same thing twice?

Yes, and nothing comes in twice. MemorAIse! keeps a fingerprint of every text that was imported into a project. If any agent, computer or file brings the same text again, it is left out, also if you edited, answered, replaced or dropped it since. Capitals, spaces and punctuation don't count. A text in other words is a new item, because it can mean something else.

So you can import a list again after you added to it, and only the new items come in. What you dropped by mistake is under **Dropped imports** on **Questions**, where you can bring it back.

## Can I delete the file after the import?

A list such as `open-items.md` or `TODO.md`, yes, once you have kept or dropped everything from it. Import it once more: if nothing new comes, MemorAIse! says that you can delete it. It never deletes a file itself. If the list stays, agents may go on reading old items there.

Keep instruction files such as `CLAUDE.md`, `AGENTS.md` or `QWEN.md`. They tell the agent how to work.

## Do agents still write memories of their own?

At every start, MemorAIse! tells them that it is the only place for what is worth remembering about the project, and for open questions. They should then not write that into their own memory, or into lists such as `TODO.md`, unless you ask for it. An agent can still ignore an instruction, and MemorAIse! can't prevent that. If you think something was left there, ask the agent to do `/import-memories` again.

## Why does an imported item name a computer that is newer than the decision?

Because it says where the text was found, and when it was imported. It doesn't say where the decision was made. If you copied an old project to a new laptop and imported it there, the item names the laptop. The day of the decision is shown too, if the agent's own notes had it. [More on imported items](dashboard.md#imported-items)

## Which permissions does the GitHub token need?

One, for issues, and you choose how much:

- **Issues: Read-only** shows the repository's issues and labels in MemorAIse!. An issue with the label "on hold" on GitHub is on hold here too.
- **Issues: Read and write** does the same, and putting an issue on hold here also sets the label "on hold" on GitHub. Lifting the hold takes it off.

MemorAIse! writes nothing else to GitHub, and never takes off a label that it didn't set. A public repository can be read without a token. [How to set it up](dashboard.md#what-the-token-may-do)
