# The dashboard

It needs no AI agent, and works on a phone and in dark mode too. Only the computers that want to connect appear by themselves. For everything else, reload the page to see what changed. The pictures show made-up projects. Long lists show 10 items at a time. The dropdown below them sets 20, 50 or 100 for every list, and the browser remembers it. Once you are signed in, the version of MemorAIse! that the server is running is at the bottom of every page.

To share an entry, a question or a work item, open it and copy the address from the browser's address bar. It opens the same item for anyone who can sign in to the project. If the address starts with `localhost`, it works only on the server itself: open the dashboard at the server's network address first.

[Projects](#projects) · [Access](#access) · [People](#people) · [Backups](#backups) · [Help](#help) · inside a project: [The bar](#the-bar-of-a-project) · [Quick start](#quick-start) · [Agent Memory](#agent-memory) · [Decision tree](#decision-tree) · [Questions](#questions) · [Work](#work) · [Conflicts](#conflicts) · [Agent activity](#agent-activity) · [Areas](#areas) · [Settings](#settings)

## Projects

How much each project holds, when it last changed, and whether an open question, a conflict or a possible overlap needs you. Projects whose names share their first part, such as `clients/acme` and `clients/bakery`, stand together under a heading, here `clients`. That is only for finding them: each keeps its own memory. The bars show the changes in each of the last 12 weeks. The dark band connects a computer to this server. While a computer waits to be allowed, the band moves to the top and says so. The AI agents panel is a placeholder: it doesn't work yet.

![The list of projects, two of them together under the heading clients](images/project-groups.png)

If you chose EmbeddingGemma in the setup, the page shows how far its download is, and why if it stops. Search uses the built-in model until then.

![The download of the search model](images/model-download.png)

At the very start there is one thing to do: create a project. Its memory is created with it.

![The dashboard before the first project](images/first-start.png)

The page of a new project shows its computers, and what to do next, until something is saved in it.

## Access

Which computers may use which projects, and where you allow a new one.

**New computer** shows the command to run on it. While it waits, the computer is at the top of the page with its code, and the Projects page says so at its top. [How to allow it](connect-agents.md)

![A computer that wants to connect](images/allow-request.png)

If you aren't the admin, type the code that your computer shows. You see only your own requests that way.

The computers are in one list. The one you are on comes first, marked **This computer**. The first time, choose it from the computers that the server knows, or create it. If you open the address that the connect command prints, it brings the name along.

![Choosing this computer](images/this-computer.png)

![The Access page](images/access.png)

A project that isn't connected yet shows the next step: the command to run in its folder, with an icon to copy it. The page says so by itself when the command is done, and then what comes next.

![The next step for a project](images/next-step.png)

**Missing an agent?** connects one more agent on a computer that is connected already, or updates one that lacks a newer command. Choose the agents, and run the command in the project's folder on that computer. It doesn't ask for the agents again, and the others stay as they are.

![The command for one more agent](images/missing-agent.png)

The other buttons are icons. Their name appears when the mouse or the keyboard is on one. On a phone it always stands beside the icon. Those that take something away are red.

![The name of a button](images/access-used.png)

If you open the dashboard from another computer, choose **I'm on another computer**. It only changes which computer the page shows as this one, and deletes nothing.

![Choosing another computer](images/other-computer.png)

**New computer** gives you a command to run there. If you'd rather not run it, **add it by hand** is below the command: you tick the projects that the computer may use, and download its project files yourself.

![Adding another computer](images/add-computer.png)

With many computers, search by the name of a computer or project. If there are more than four besides yours, a dropdown chooses which ones to see.

![Finding a computer or project](images/find-on-access.png)

**Choose projects** changes what another computer may use. If you untick a project, its file there stops working at once. On this computer every project is already listed, so you use **Remove access** beside the project instead.

![Changing the projects of a computer](images/change-projects.png)

The page also shows which computers are connected to each project, when they last used it, and which files are still to be downloaded. The connect command tells the server when it ends, so a computer is shown as connected before any agent was opened there. An open page shows it within a few seconds. In the window that sets up a project, **Test** says whether the computer is connected.

![Testing the connection of a computer](images/connect-test.png)

**Create a new file** replaces a lost project file. The file in the folder keeps working until the new one is used for the first time. After that only the new one works. To repair a connection you don't need this, because the connect command gets the right file by itself.

![Replacing a project file](images/replace-file.png)

**An old file:** if an agent is refused because the file in its folder is an old one, the Projects page and this page say so for a day, with the command that repairs it.

**Remove this computer** cuts a computer off from all projects at once, for example a lost laptop.

![Removing a computer](images/remove-computer.png)

## People

For the admin. Add someone, choose their projects, and pass on the password, which the page shows once. Each person then adds their own computers and downloads the project files for them. Everyone on a project shares its memory.

![Adding a person](images/add-person.png)

![The new login, shown once](images/person-login.png)

![The list of people](images/people.png)

People see only the projects shared with them:

![What Anna sees](images/persons-projects.png)

| | Admin | Others, in their projects |
|---|---|---|
| Read, search, add, replace and retire entries, answer questions, settle conflicts | Yes | Yes |
| Allow, add and remove computers, choose their projects, download project files | For all computers | For their own computers |
| Add and delete projects, manage people | Yes | No |

When you take a project away from someone, the project files they created for it stop working. When you remove someone, their computers are cut off too.

## Backups

For the admin, in two parts. **Back up now** is above both. See [Backup and restore](backup.md).

**Backups taken** lists every backup, newest first, with when it was made, why, and its size. Delete one with its trash can, or tick several and choose **Delete**. **Delete old backups** takes all that are older than the days in the settings.

![The backups taken, with two of them ticked](images/backups.png)

It asks before it deletes anything, and says how much space the old ones free.

![Deleting the old backups](images/delete-backup.png)

**Settings** has the times and days, how long copies are kept, and the folder.

![The settings for backups](images/backup-settings.png)

## Help

This documentation, inside the dashboard, for everyone who can sign in. The list on the left has all pages, and the sections of the open one. On a phone it is a dropdown. Each page and section has its own address, to copy. It comes from your server, so it works without internet and fits the installed version.

![The help, with its pages on the left and the first page open](images/help.png)

## The bar of a project

Each page of a project has an icon in the bar. The page you are on also shows its name. For the others, the name opens beside the icon when the mouse or the keyboard is on it. A number says how much waits for you there. On a phone and in a narrow window the names always show, and the bar scrolls sideways.

![The name of a page in the bar](images/bar.png)

## Quick start

The first page of a project. It sums the project up:

- **Waiting for you**: open questions, imported items to keep or drop, conflicts and possible overlaps. Each number leads to its page.
- **Activity in the last 30 days**: one column per day, with what agents did and what people did in two colours. Rest the mouse on a day for its numbers.
- **Current decisions by area**: the six largest areas, and the others together.

Below, it says what Questions, Decision tree and Agent Memory are for, with an example. While nothing is saved yet, it helps you to connect a computer instead of showing graphs.

![Quick start](images/quick-start.png)

Tick **Hide Quick start from the navigation bar** when you know it. Projects then open on Agent Memory. The same tick is in the [Settings](#settings), to bring it back. It counts for all projects, in this browser.

## Agent Memory

Everything that agents and people saved. The areas are in a panel on the left, with the number of entries in each. **All** shows everything, and **No area** what applies to the whole project. The arrow at the top closes the panel, and this browser remembers that. Closed, it is a button that says which area you see. On a phone the panel is above the list, and closed until you need it. The address names the open area, so you can copy it. Each entry shows the computer and agent that saved it.

![The entries of a project](images/entries.png)

Choose an area, or show one kind:

![Only the entries for storage](images/one-area.png)

![Only the mistakes](images/mistakes.png)

**Search** works by meaning, the same as for the agents. It looks in all areas, and the panel then says how many results each one has. Here the rate limit comes first, although it mentions neither speed nor a website.

![A search by meaning](images/search.png)

**Open an entry** with a click on it. It unfolds in the list, and a second click closes it. What matters most comes first, and the rest is on tabs:

- **Decision**, **Note** or **Mistake** is what it says. If a decision waits for something, that stands above it, with a button such as **Answer**.
- **Why** has the reason, and who wrote it when, with which agent and model. It is called **Who** if there is no reason.
- **Issues** has its GitHub issues, what it depends on, and **Hold**. It is called **Depends on** if GitHub isn't connected.
- **History** has what it said before, and **Retire**.

![A decision that is open in the list](images/entry-open.png)

The address in the browser names the entry while it is open, so you can copy it. The names of decisions on other pages, such as the **Decision tree**, lead here too, and your browser's **Back** button takes you back.

![The history of a decision](images/entry-and-history.png)

**Replace** changes an entry. The text turns into a field in the same place, and the old version stays in the history. If you have the [text model](#drafts-by-a-text-model), **Rewrite** beside it suggests a [clearer text](#rewrite-a-text-while-you-edit-it) at once.

![Replacing a decision](images/replace-entry.png)

**Area**, beside it, says where the entry belongs, and **No area** if it belongs to none. Choose another one or create one, and the entry moves at once. What it says and its history stay the same. It stays open where it is, also if the list shows only the area that it left, and **Show it there** leads to its new place. To move several at once, use the page [Areas](#areas).

**Retire**, on the tab **History**, is for a decision that no longer applies. To change what it says, use **Replace**. Retiring needs a reason. Buttons that take something away are red, here and on the other pages. Agents stop seeing the entry, and the history keeps it.

![Retiring an entry](images/retire-entry.png)

**Add entry** saves a decision, note or mistake by hand. The topic is a dropdown of the topics you have. Type to find one, or choose **Create new** to add one in place. The area works the same way.

![Choosing a topic](images/choose-topic.png)

If you choose an existing topic, you see its current entry first, because yours replaces it. Text for a note can also be added at the end.

![An existing topic shows its current entry](images/existing-topic.png)

With a new topic:

![Adding an entry](images/add-entry.png)

**Import from an agent** brings in what an agent on your computer already knows: its own memory of the project and its instruction files, such as `CLAUDE.md`. It leaves out lists such as `open-items.md` or `TODO.md`, which you bring in with [Import from a file](#questions). MemorAIse! can't reach into an agent, so you type `/import-memories` in the agent, and what it sends arrives under [Questions](#questions). At the end the agent says which files it read, and how many items came from each.

![The command for the agent, and the agents that haven't done it](images/import-agent.png)

Each agent does this once on each computer, because each has a memory of its own, and saves what is new as you work. The button stays until every connected agent on every computer has done it, and its window names those that haven't. It is always in the project's [Settings](#settings), under **Import**.

Each computer has two flags, in the project's Settings, on the Work page and in Access: **Questions** and **Agent Memory**. They say what was imported from there. Click one to see which agent did it and when, or which one still has to.

If something was left out, ask the agent to do it again: it gets the topics that were sent before, and leaves them out. For older imports, from when a whole computer counted as one, MemorAIse! works out the agent from what it sent. If nothing of that is left, it shows the import as not done, and you can run it again. What is still waiting stays within reach.

**Compare with Lance** is there only when Lance is on in the [settings](settings.md#compare-with-lance). It shows the same search in both databases, with the time each took.

![The same search in SQLite and in Lance](images/compare-lance.png)

## Decision tree

What to do about your decisions. The page doesn't list them all, because they are in [Agent Memory](#agent-memory).

![What can be built next](images/decision-tree.png)

- **Build next:** decided, the issue on GitHub is open, and nobody works on it. Pick one and tell an agent to start it. The ⏸ button puts its issue [on hold](#on-hold).
- **Stuck:** an open question about the decision waits for your answer, its issue is on hold, or it waits for [another decision](#dependencies). Answer the question or lift the hold here.
- **Dependencies:** which decision needs which other one first.
- **GitHub issues:** [which issue](#link-decisions-to-github-issues) a decision belongs to.

They are in the menu on the left, each with its number and its own address, the newest decision first. On a phone the menu is above the list. The page opens on **Dependencies**, or on **Build next** if nothing depends on anything yet.

![What is stuck](images/stuck.png)

**Build next** needs a [connection to GitHub](#connect-github), and it is as good as the [links to the issues](#link-decisions-to-github-issues). A decision without an issue isn't in it, because MemorAIse! can't tell whether it was built. A closed issue doesn't prove that something was built, so MemorAIse! only says that it is closed. If a decision has several issues, one that is open and free is enough. A question counts if it is on the decision's topic, or belongs to the same issue.

Choose a topic to see the decision in full, with the versions it replaced and its issues: open, closed, or **state unknown**. That means that GitHub's list doesn't have this number, for example because it is a pull request or was deleted. The page follows GitHub by itself, every 5 minutes, and says when it was last read. An open page draws itself again when something changed, but never while you are writing.

### Dependencies

A decision can depend on others. While one of those isn't done, it is under **Stuck** and not under **Build next**, and it moves there by itself once they are done.

![What comes first is at the top, and what needs it is below](images/dependencies.png)

**To set them,** open the decision and choose what it depends on. You can also tell an agent, such as "the hourly prices depend on the client logins". Agents hear what a decision waits for. If one claims its issue anyway, it is told to ask you first, but it isn't refused as it is with a hold.

![Choose what a decision depends on](images/choose-depends.png)

**Step 1**, **Step 2** and so on say in which order to build. A decision that is further in needs the one above it. Those with the same number can be built side by side. **What the labels mean**, at the end of the page, explains the others.

**Suggestions:** you don't have to set them all by hand. MemorAIse! suggests a dependency only when something says that one comes first: a decision's text, such as "only after #12", an issue on GitHub, such as "blocked by #12", or an agent. Two decisions that merely name each other are not enough, and both need an open issue. Each suggestion says why it is there and what happens if you accept it. **Accept** makes the one wait until the other is done, and keeps those of the two that were imported and wait for your choice. Nothing counts before, and what you drop with **Drop suggestion** doesn't come back.

**Let an agent suggest what has to be built first:** the texts often don't say it, but an agent that reads the code can find it. Copy the sentence there and give it to an agent in the project's folder. What it finds appears as suggestions. The agent must have been connected or updated with version 0.62.0 or later.

**Right after an import** most decisions still wait for you on the Questions page, so they don't count yet, and agents don't see them. The tree shows them as **Not kept yet**, and **Accept** on a suggestion keeps them too. **Show more** opens the whole text, with where it was found. If a decision names exactly one issue, it belongs to that issue once you keep it. Change that under **GitHub issues**. Items that clash with something are left out here: settle those on the Questions page.

![Decisions that were imported and not kept yet, with suggested dependencies](images/suggested-dependencies.png)

Under **Build next** you settle them one by one: **Keep**, **Edit** or **Drop**. **Look for duplicates**, above the list, finds those that say nearly the same, and a line then names them. **Compare them** shows both with one text that stays, which you can change. **Keep this text** there makes it the current entry, and **Save for later** leaves one of them for you to keep or drop. Finding those under different topics needs the search model.

![Imported decisions under Build next, one of them opened](images/not-kept-yet.png)

- **When is a decision done?** When all its GitHub issues are closed. A decision without an issue is a rule, such as "Python 3.13 as the minimum". It counts at once, unless a question on it is open or it waits for another decision itself.
- **Check again:** a decision that this one depends on got a new version, or was retired. Read what it says now. If yours is still right, choose **It still holds**. Otherwise open it and replace it. It isn't in **Build next** until then.
- **From GitHub:** if an issue is marked there as blocked by another one, that counts too, also across repositories. MemorAIse! only reads this, for the 60 newest open issues that belong to decisions. It needs a token, and **Issues: Read-only** is enough.

### Link decisions to GitHub issues

**GitHub issues** suggests which issues your decisions and open questions belong to. MemorAIse! reads the connected repository by itself for that, and what your computers reported about their local repositories: branches that name an issue, and commits that fixed one. Nothing is linked until you say so.

![A decision with the issues that it may belong to](images/scan-github.png)

- **Link to #14:** the decision belongs to this issue. **Build next** and **Dependencies** then follow the issue.
- **Drop GitHub suggestion:** the issue is never suggested for this topic again, also not after the decision changes.
- **Unlink**, below **Linked**, takes a link away. This issue isn't suggested again either.

Each choice counts at once, and **Undo** takes back the last one. With more than five suggestions you can tick several. To link an issue that isn't suggested, open the entry, and choose **Issues** on its tab **Issues**.

**What is suggested:** every issue that the text names, such as `#14`, also a closed one. A number that is only in the reason doesn't count, because it is often just an example. Of the other issues only open ones, and only if most of what the issue's title or its branch says is in the decision too. Everyday words such as "open" or "ask" don't count. So those that say the same in other words, or in another language, are missing.

New decisions and questions are compared with the same issues at once, also those you import.

## Questions

What is still undecided: what agents asked you, and what you [imported](#imported-items) and haven't chosen yet. The menu on the left shows one part at a time, each with its number:

- **Important:** what you marked with the star ☆, questions and imported items alike. Choose the star again to take the mark off. To mark several imported items, tick them and choose **Important**. Agents don't see the mark.
- **Agents' questions:** their work may wait for an answer. First come those whose issue somebody works on, then those that hold up the most decisions, and then the others, the oldest first. **Holds up 3 decisions** counts the decision that the question is about, and those that [depend on it](#dependencies). A decision whose issues are all closed doesn't count.
- **Imported:** what came from a file or an agent, by area.
- **Clashes:** imported items that differ from a current entry, or whose topic has another open question or was answered already.
- **Duplicates:** imported items with the same topic, [side by side](#the-same-topic-from-several-agents).
- **Probably over:** questions about one step of the work that has likely passed.
- **Closed:** the questions that were answered or dropped.
- **Dropped imports:** what you dropped of the imported items. You can bring it back there.

A part that holds nothing isn't in the menu. The page opens on the first one. When you are done with one, it goes on to the next. On a phone the menu is above the list.

If a part belongs to several areas, choose one below the menu. The arrow beside **Areas** folds them up.

![The parts of Questions in the menu on the left](images/question-parts.png)

![What is important](images/priority.png)

### Finding something

**Find in the questions and imported items**, at the top, narrows the list while you type. It looks in the topic, the whole text, the reason, the area and the issue numbers, such as `#12`. If you type several words, all of them have to be there. It looks in all parts at once, and the numbers in the menu count only what was found. So **Closed 2** tells you that two closed questions match too.

![Questions that say robots](images/find-questions.png)

Two dropdowns choose where it came from, and you can tick more than one line in each:

- **All computers**, or only what came from some of them. **Added in the dashboard** stands for what no computer sent, such as a file that you chose here. 
- **All models**, or only what some AI models asked or found, by the same names as on the Agent activity page. **Unknown model** stands for an agent that didn't say which one it used, and **Added by a person** for what no model sent.

Each is there once there is more than one to choose from. They count for all parts, and so do their numbers.

![Only what some models asked or found](images/filter-model.png)

**Answer** saves your answer as the current decision on that topic, in [Agent Memory](#agent-memory). What stands in the field **Decision** is saved exactly so. Afterwards a line on the page leads to it. If there is one already, you see it first, because yours replaces it. An agent that is working hears it while it works, one that waits for you with your next message. [When exactly](daily-use.md#questions-you-havent-answered)

If the question names its options as (a), (b) and so on, they are buttons, and the recommended one is marked. A click fills in the decision. Change it as you like, for example to add a reason. Nothing is saved before **Save the decision**. An answer such as "Yes" is refused, because it says nothing to somebody who hasn't seen the question.

If an option is only a word or two, such as "Redis", and the [text model](#drafts-by-a-text-model) is installed, it writes the decision from the question and the option. Read it before you save. Without the model, the option itself is filled in, and you complete it.

**Area** offers all areas of the project, also those that only questions or imported items have so far. If the question or its topic has one, it is chosen already. **Rewrite clearly** below the decision suggests a clearer text, if you have the text model.

![Answering a question with one of its options](images/answer-question.png)

**Asked 3 times** beside the topic says how often agents asked this question with the same options, also under another topic. It stands there once, with the newest wording. If it was asked with other words or options, the older texts are under **Asked before in other words**, each once.

![A question that was asked three times](images/question-asked.png)

**If you answered it already**, the same question doesn't come back: an agent that asks it again, also under another topic or in words it had before, hears your answer instead. In other words it may be another question, so it is listed, with the day of your answer and the current decision. If that says it all, choose **The current decision answers it**. An imported copy in the same words goes to **Dropped imports** once you answer. A question opens again only if its decision was retired.

**What the agent wrote with it** shows the text that stood around the question, if an agent asked it with 0.71.0 or newer.

**Ask an agent to explain it** stands at a question that doesn't say what it is about, such as "Should I sort that list by date?". The next agent that starts in the project or gets a message from you looks it up in the code and the issues, and asks it again with its context. Its options then become buttons. If you know what it was about, write the decision yourself instead, or choose **Drop**.

![A question that doesn't say what it is about](images/question-context.png)

**Drop** closes a question that no longer matters, with a [reason](#why-you-drop-something).

**Probably over** holds the questions about one step of the work, such as whether to fix something before a release, and those that an agent asked after their GitHub issue was closed. The first are ticked already. Look at them, untick what still needs an answer, and choose **Drop**. No decision is saved. A star keeps a question out of this list.

![Questions that are probably over](images/questions-over.png)

**Questions whose GitHub issue is closed** close by themselves, at the next check of GitHub. So do imported ones that you haven't kept yet. A question belongs to the issues that it was given, and to those that its text names, such as #14. All of them have to be closed. If one is still open, or GitHub doesn't say, the question stays. So does a question with a star, and one whose answer waits under **Conflicts**. Decisions are never touched.

An issue that is still open stands beside the question, as a small GitHub logo with its number. It leads straight to the issue.

![Two imported versions of one question side by side, with the buttons on one line and a GitHub logo for each open issue](images/questions-issues.png)

**Closed** lists the questions that were answered or dropped, by whom and when. The answer itself is an entry, so it isn't repeated there: **See the entry** opens it. Agents get the open questions only. They read the closed ones just when they ask for them. If a question was dropped by mistake, open it there and choose **Open again**. One that was closed for its issue gets a star then, so that it isn't closed again.

If GitHub is [connected](#work), **Choose issues** says which issues a question belongs to, and **Change issues** corrects it. Often it is there already, because agents name it.

![Two open questions](images/questions.png)

![A question that was answered and one that was dropped](images/questions-closed.png)

![Only the questions from one computer](images/filter-computers.png)

### Why you drop something

**Drop** asks for the reason. A question needs one. For imported items you can leave it out, and one reason counts for all that you ticked.

- **Reasons used before** lists what you wrote earlier in this project, the most used first. Choose one, and change it if you like.
- **Rewrite clearly** turns what you typed in a hurry into one clear sentence, in the same language. The button is there if you have the [text model](#drafts-by-a-text-model). It takes about 2 seconds. The first time takes longer, up to a minute on a slow or busy computer, because the model has to start.
- Your own words stay below the sentence, and those it left out or changed are marked. **It can have mistakes**, so check it. You can change it, or choose **Use my words**. Nothing is saved before you choose **Drop**.

![The reason for dropping two items, rewritten](images/drop-reason.png)

### Imported items

**Import from a file** brings in the list you kept until now, such as `open-items.md`. Choose a Markdown, text or CSV file, or paste its text. The button is on Questions until something was imported. After that you find it in the project's [Settings](#settings), under **Import**. In an agent, `/import-questions` does the same with a file in the project's folder, and so does `memoraise import` in a terminal.

![Choosing the file](images/import-file.png)

The file is split by its headings, lists and tables, without an AI, and then you choose what to keep. What is ticked off or closed in the file, or isn't clearly open, starts under **Dropped imports**. Decisions, notes and mistakes in it become [entries](#agent-memory), and never replace a current one.

![Choosing what to keep](images/import-choose.png)

What [an agent sent](#agent-memory) is in the same list, under **Imported**. Open a line to read all of it. The buttons beside it keep it, edit it or drop it, and with the ticks you do that for several at once. Each choice counts at once, so you can stop and come back. Only **Drop** asks first, once for all that are ticked.

To change the area of several, tick them, choose one beside **Move to** or create it, and choose **Move**. It goes along when you keep them. A question keeps its area too, for its answer.

Each item says where it was found and when it was imported, such as "Found in a file on laptop (claude-code), imported on 30 Dec 2026". That is where the text was on that day, not where the decision was made: the file can be older than the computer. It still says so after you keep it. If the agent's own notes hold the day of the decision, it says that too: "Decided on 3 Sep 2026". Agents leave the day out when they don't know it.

No agent can read an item before you keep it. Only one that imports its own memory gets the topics, so that it doesn't send the same again. An item never becomes a decision by itself, and none replaces a current entry: if one says something else, it goes to the [Conflicts page](#conflicts). What you drop is under **Dropped imports**, with your [reason](#why-you-drop-something) if you gave one. You can bring it back there.

![Choosing from what an agent sent](images/import-proposals.png)

To correct an item, use its pen. It opens in its place in the list. Choose its topic and area from the existing ones, or create new ones, and change the text. **Save and keep** saves it as an entry or a question, and takes it off the list. **Save for later** saves your changes, and it goes on waiting. **Cancel** closes it as it was. If you click away with changes, the page says once that they aren't saved. If the topic has a current entry, the form shows it, and says what happens when you keep the item.

![Correcting an imported item](images/edit-proposal.png)

**Differs from the current entry** beside an item means that you kept or saved something else on its topic before. The line below it shows what that entry says. Open the item to see both texts side by side, with the words marked that only one of them has:

- **Keep the current entry** drops the imported one.
- **Replace it with this one** makes it the current entry. The one before stays in the history.
- **Edit it first** lets you change the text before it replaces the entry, or have it [rewritten](#rewrite-a-text-while-you-edit-it).

![An imported item beside the current entry](images/differs.png)

If you tick several and choose **Keep**, those that differ go to the [Conflicts page](#conflicts), and nothing is replaced.

#### The same topic from several agents

Several agents, or one agent on several computers, often read the same file, such as `CLAUDE.md`, and each writes it down in its own words. These texts stand side by side, with the words marked that no other one has, and a line says where they came from.

![Two texts on one topic](images/same-topic.png)

- **Keep this one** keeps it and drops the others.
- **Keep both** asks for a topic for each, because a topic holds one entry.
- **Merge into one** lets you make one text of them. The [text model](#drafts-by-a-text-model) writes it as soon as the window opens. If you type before it is ready, your words stay. You can also get there from the pencil.
- **The pencil** changes one of them, or has it [rewritten](#rewrite-a-text-while-you-edit-it).
- **Drop both** drops them all.

If you tick several items and choose **Keep**, those with a clear topic are kept, and the ones that need a choice go on waiting.

To settle all of them at once, choose **Remove the duplicates** under **Duplicates**. If no topic is there twice, it is called **Look for duplicates**, and stands under **Imported**. It lists what came several times, under one topic or several, and what a current entry says already, with the one text that stays.

The list is made when you choose that button, and stored. It stays as it is, also after a restart or an import, until you choose **Look again**. What you settle leaves it. Above it stands when it was made, and how many imported items came or changed since then. A new search compares only what is new with the search model, so it is quicker than the first.

- The longest text stays. A sentence that only another one has is added to it and marked.
- If two texts may contradict each other, they come first, with a warning. Leave only what counts.
- You can change each text, or choose **Use only this one**. What has no tick stays as it is.
- Items that say the same under different topics, such as `robots` and `robots-txt`, are one group marked **Different topics**. If they are only about the same thing, the group has no tick, and is at the end of the list.
- Under **Topic for the text that stays**, choose any topic of the project, or **Create new**. If that topic has a current entry or an open question, it says so beside it. Nothing is replaced then: the text waits under **Clashes**, where you compare the two.
- If a text or the current entry changed after the search, the group says **Changed since**. It can't be settled until you look again, because what it suggests was made from the old text.

![What goes and what stays](images/say-the-same.png)

The text that stays has the mark **Stays**, the others **Will be removed**. Each group has its own buttons, and what you wrote in the other groups stays:

- **Keep this text** makes it the current entry on its topic. If the topic has one already, you see both first.
- **Save for later** leaves one text under **Imported**, for you to keep or drop.
- **Keep both** gives each its own topic.
- If a current entry says it already: **Keep the current entry**, **Replace it with the imported text**, **Edit the current entry** or **Keep both**. The version before stays in the history.

**Remove selected duplicates** settles all that are ticked at once. A long list has pages, and the other pages stay as they are. One item of each group goes on waiting for you to keep it, and **Undo** brings all back. It compares by meaning with the [search model](settings.md). Without one, it puts all sentences together, and you shorten the text yourself. [How often it is right](how-it-works.md#imported-items-that-say-the-same)

Exactly the same text, apart from capitals, spaces and punctuation, never stays twice: all but one go to **Dropped imports** by themselves when the server starts. Whatever is dropped, you can bring back from there.

If somebody else answered differently in the meantime, both answers are on the [Conflicts page](#conflicts). [How it works](daily-use.md#questions-you-havent-answered)

## Work

Every GitHub issue once, with who is building it, and the open questions and decisions that belong to it. Choose a question to answer it, or a decision to read it. The menu on the left shows one of four lists at a time, each with its own pages.

![Two issues being built, one of them on two computers](images/work.png)

- **Being built:** what agents claimed, and the branches that each computer reported. Work without an issue is here too. **On more than one computer** means that two computers have different branches for the same issue.
- **Not started:** the open issues that nobody works on. Those with an open question come first, because they wait for you.
- **On hold:** what nobody may start for now, and why.
- **Finished:** claims that ended, and issues that a merged commit fixed, the newest first.
- **Not an open issue on GitHub:** somebody still works on it, but it was closed there, or the number is that of a pull request.

**Done** ends a claim as finished. **Release** ends it as given up, so that others can take the work. Both ask first. Neither changes anything in git or on GitHub. [How it works](daily-use.md#when-two-computers-could-build-the-same)

![Four issues that nobody started](images/work-not-started.png)

### On hold

Some work is decided, but not for now. Put its issue on hold, and no agent on any computer can start on it. When a session starts, agents hear what is on hold and why. If one claims it anyway, the server refuses and gives the reason. An open session hears while it works, or at your next message.

![Work on hold, with the reasons](images/on-hold.png)

- **Put on hold:** the ⏸ button beside an issue in the Decision tree and on the Work page, and a button at a question or an entry that has an issue. Give the reason. You can also tell an agent, such as "put #24 on hold until the release".
- **Lift the hold** stands beside the reason, wherever the issue appears. An agent can lift it too, but only when you say so. If an entry still says that the issue is on hold, you are told to replace it, because agents read that too.
- **On hold on GitHub:** an open issue with a label such as `on hold`, `on-hold` or `status: on hold` counts as on hold here too. If somebody else set the label, take it off on GitHub to lift the hold.
- **The label on GitHub, set from here:** if you [allow it](#what-the-token-may-do), a hold that you or an agent set here puts the label on the issue, and lifting it takes the label off. If somebody takes that label off on GitHub, the issue is still on hold here, and the page says so.
- **On hold according to a text:** a decision, note or question can say that an issue is on hold, while nothing stops an agent. The Decision tree and the Work page say how many such issues there are. For each one, choose **Put on hold** or **It isn't on hold**. Only the English words "on hold" and "postponed" are found, and only if the text names an issue or belongs to one.

A hold ends by itself when the issue is closed on GitHub.

### Connect GitHub

Without GitHub the page still shows claims and branches. To see all open issues, the admin opens **GitHub** in the project's [Settings](#settings). Everything is there, and it shows what is chosen now. First comes the token: a new one, one that is already saved, or none for a public repository.

![Choosing the token](images/connect-github.png)

Below it are the repositories that GitHub shows for this token. If one has the same name as the project, it is already chosen. The names don't have to be the same: where they differ, the project's page shows the repository below its name. A repository that isn't in the list can be typed as `owner/name`.

![Choosing the repository](images/choose-repository.png)

- **The token** is a fine-grained personal access token. Choose yourself or the organization as its resource owner, and under repository access only the repositories to connect. It needs one permission, Issues, as Read-only or as Read and write: see [below](#what-the-token-may-do). GitHub adds [Metadata, Read-only](https://docs.github.com/en/rest/authentication/permissions-required-for-fine-grained-personal-access-tokens) by itself, which is enough for the list of repositories. The links in the tab open GitHub with the permission filled in. An organization may have to approve the token first. A public repository needs no token, but GitHub then allows only 60 requests an hour.
- **A repository is missing from the list** if it wasn't chosen for the token, or if its organization hasn't approved the token yet.
- **What is read:** the number, title, labels, assigned people and date of each issue. What is written is only the label for on hold, and only if you allow it.
- **When:** by itself every 5 minutes. **Check GitHub now** in the Settings, under **GitHub**, does it at once and reads every issue again. If it fails, the last list stays, and the page says why.
- **Where the token is:** in the server's database, so also in its backups. Agents and other people never get it. Everybody with access to the project sees the titles of the issues, also those of a private repository.
- **One repository for each project.** The issue numbers on questions and entries belong to that one.

#### What the token may do

| Permission on GitHub | What you get |
|---|---|
| **Issues: Read-only** | The issues and their labels show here. An issue with the label "on hold" on GitHub is on hold here too |
| **Issues: Read and write** | The same, and a hold set here puts the label "on hold" on the issue on GitHub. Lifting it takes the label off |

![Connected, with a token that can only read](images/token-can-read.png)

![Connected, with a token that may set the label](images/label-on-github.png)

Choose the same under **What MemorAIse! may do**. If you choose to set the label, MemorAIse! tries at once whether the token may write, by creating the label in the repository if it isn't there yet. If the token can only read, it says so and saves nothing. Issues that are on hold already get the label then too.

- **It writes only this label.** It never changes anything else in an issue, and never takes off a label that it didn't set. GitHub has no permission for labels alone, so the token itself could change issues in general. If you don't want such a token on the server and in its backups, choose Read-only.
- **What the saved token can do** is ticked in green and folded away. Only what is missing stays open, with its link. If the token expired or GitHub refuses it, the page says so. MemorAIse! looks when you connect, with **Check GitHub now**, and about once an hour.
- **To change it later,** open the token in [your tokens on GitHub](https://github.com/settings/personal-access-tokens), give it the other permission, and choose the same here. If your organization approves tokens, it may have to approve this too.
- **If GitHub refuses or can't be reached,** the hold counts here anyway. The pages say what went wrong, and the next check tries again.

To change which issues a question belongs to, choose **Change issues** at it, or **Choose issues** if it has none. At an entry, it is the button **Issues** on the tab **Issues**.

![Choosing the issues of a question](images/choose-issues.png)

## Conflicts

**A conflict:** an agent tried to change a decision that had already changed. Nothing was overwritten, and you pick the version to keep.

Each topic has one card, however many agents disagree. It shows the current decision and every version that wasn't saved, with who wrote it and why. If several agents wanted the same, it stands there once, with all their names. In each version, the words that the current decision doesn't have are marked, and in the current decision those that no version has.

![Three agents want to change the same decision](images/conflicts.png)

![What happens to the other versions](images/settle-conflict.png)

**One choice settles the whole card.** Choose **Keep current**, or **Use this version** on one of the others. A window shows its text, which you can change first, and says what is lost. Nothing happens before you confirm. A version that you changed is saved in your name. The versions you don't choose are dropped and don't go into the history. If another agent's version arrives while you decide, it isn't dropped: it stays for you to look at.

**A possible overlap:** current decisions under different topics may be about the same thing. All are saved. Those that are paired with one another stand together on one card, so what you choose for one pair can't undo another. The underlined sentences are why they are there, and the words in them that the other one doesn't have are marked. With more than two decisions, the same number stands at the sentences that belong together.

For each decision, choose what happens to it:

- **Keep:** it stays as it is.
- **Merge:** it becomes one decision with the others where you chose this.
- **Retire:** agents no longer get it.

The line beside the button says what will be current afterwards, and the button does all of it at once. If something is merged or retired, a window asks you first. Nothing changes before that, and the old texts stay in the history.

![Three decisions on one card, two to merge and one to retire](images/possible-overlaps.png)

**If you merge,** choose the topic and the area in the window, and edit the text. It starts with all the texts. The [text model](#drafts-by-a-text-model) then writes one clear text by itself, if they don't seem to contradict each other. Compare it with the texts below it, where the words it left out or changed are marked.

![Merging two decisions, one of which was kept earlier](images/merge-overlap.png)

**What you keep** doesn't come back together, unless one of the underlined sentences changes. If a decision that you kept comes up again with another one, the card says beside what you kept it, and when. The window says it once more before it is merged or retired.

**To edit one,** press the pen beside its topic, for example to take out what another one says already. You see the others below your text. The page then shows at once if they still overlap.

![Editing one decision, with the others below it](images/edit-overlap.png)

MemorAIse! measures only how similar decisions are, not whether they contradict each other. So some on a card are fine as they are, and it also misses some. [How well it works](how-it-works.md#possible-overlaps)

## Agent activity

What your agents did and wrote, on every computer: what they saved, replaced and retired, the questions they asked, the versions that were not saved because of a conflict, the work they took on, and what they sent from their own memory. What people change in the dashboard is not here. The [Quick start](#quick-start) counts both.

At the top, each agent has a line with one square per day for four weeks, darker for more. The arrows lead to earlier weeks. You can filter by kind, computer, agent and model.

![What each agent did, day by day](images/activity.png)

Choose a square to see only what that agent did that day.

![One agent on one day](images/activity-one-day.png)

![The agents of one computer](images/activity-one-computer.png)

**Show more** opens a question, or a version that was not saved, that is cut off. The names of entries lead to their whole text.

A **bell** marks what waits for you, and says what to do: **Answer** a question, **Choose a version** in a conflict, **Check the overlap** of two decisions, or **Keep or drop** what an agent sent from its memory. It leads straight there, and goes away once that is done. **Show only these** leaves only what has a bell.

What an agent sent from its memory counts on the day that it was sent, not on the day that you kept it.

## Areas

Moves several entries to another area at once. Tick them, choose an area or create one, and choose **Move**, which waits until you have done both. **Show more** opens a text that is cut off, with its reason. **No area** takes them out of their area, so that they apply to the whole project. What the entries say and their history stay the same. To rename an area, show only that one, select all, and move them to the new name. For a single one, you can also open it in Agent Memory and choose its **Area** there.

![Moving two entries to a new area](images/move-entries.png)

## Settings

Its parts are in the menu on the left, and each has its own address.

**Brief:** what the project is, its goal and where it stands. Everybody with access to the project can change it there. [How agents use it](daily-use.md#the-project-brief)

**Save** in these parts is off as long as nothing differs from what is saved, and the text beside it says so.

**GitHub:** the admin can choose the token and the [repository](#connect-github), or disconnect it. **Check GitHub now** reads all issues at once, without waiting for the next sync.

**Topics:** which topics could be [merged or grouped](#reduce-topics), and which texts could be [clearer](#clearer-texts).

**Local models:** the models on the server's computer, what each is for, and if it is installed. While one is downloaded, a bar shows how far it is, also on the Projects page. To add or remove one, [run the setup](install.md#change-the-settings).

![The local models, two of them being downloaded](images/local-models.png)

**Import:** names the files that were imported, how many of their items still wait, and which file [you no longer need](faq.md#can-i-delete-the-file-after-the-import). It brings in a [list from a file](#imported-items), or [what an agent remembers](#agent-memory), and says which agents have done it.

**Computers:** which ones use the project, and which agents are connected there or saved something from it.

![A project's settings, with a card for each computer](images/settings.png)

**More:** hides [Quick start](#quick-start) or brings it back. The admin can also delete the project with its memory here, after typing its name. Other projects aren't touched.

![Deleting a project](images/delete-project.png)

**About MemorAIse!:** your version, and links to MemorAIse! on GitHub, its discussions and the form to report a bug. This has nothing to do with the repository that you connect under **GitHub**.

### Reduce topics

Agents often save the same thing under different topics, such as `ticket-priority` and `priority-levels`. **Topics** in the project's [Settings](#settings) says how many there are. When you open it, the local AI compares them all and suggests what could be merged or grouped. That is the model that also does the search by meaning. No entry changes before you accept a suggestion.

A **topic** is one subject with one current entry, such as a decision. An **area** is a folder for several topics.

![Suggestions, each with the topics now and the one they would become](images/reduce-topics.png)

- **Merge into one topic:** topics that say nearly the same. On the left they are as they are now, on the right is the entry that would replace them. It has one clear text, framed as **Suggested text** and written by the [text model](#drafts-by-a-text-model), or without that model all their texts, one below the other. If they contradict each other, choose **Edit** and leave only what counts. You can accept one suggestion, or select several and accept them together. The old topics stay in the history. GitHub issues go along, and so does an open question, unless the new topic has one already. If a topic has a [conflict](#conflicts), settle that first.
- **Group in an area:** topics that could share an [area](#areas). Each stays a topic of its own. The area is at the top of the group. If a name fits well, it is chosen already: an area that you have, or a new one. Choose another from the dropdown, or create one. Tick the topics that belong there, even if it is only one. The button says what will happen, such as **Put 1 topic in ui**. Topics without a tick stay as they are, and the group isn't suggested again. Needs EmbeddingGemma.
- **Clearer texts:** a [suggested text](#clearer-texts) for a topic that stands alone.
- **Left as they are:** what you left as it is, texts that you kept included. Choose **Suggest again** to change your mind.

**Edit** opens a suggestion on its own page. Choose which topics are in it, the name, the area and the text. **Save for later** keeps your changes with the suggestion, and still no entry changes.

![Changing a suggestion before accepting it](images/edit-suggestion.png)

![Related topics with a suggested area](images/related-topics.png)

#### Clearer texts

An imported note is often one long sentence. **Topics > Clearer texts** suggests a shorter wording for such a topic: the text now on the left, the **Suggested text** in a frame beside it, with the words that differ marked. It needs the [text model](#drafts-by-a-text-model).

![Texts now, each with a suggested text in a frame](images/clearer-texts.png)

- **Accept suggestion** makes it the current text. The old one stays in the history.
- **Edit** lets you change it first.
- **Keep my text** refuses it. That text isn't suggested again, unless you choose **Suggest again** under **Left as they are**.

The model starts when you open this list. It reads only texts with a sentence of 22 words or more, 10 at a time, about 5 seconds each, and stops when 10 suggestions wait for you. The line at the top says how many it has read. **Most texts get no suggestion**, about three of four, because the new one lost something, said something else or was hardly clearer. Topics that could be merged come first under **Merge into one topic**. Imported items are read once you have kept them.

#### Rewrite a text while you edit it

Wherever you write or change a text that agents will read, **Rewrite clearly** is below it: an entry, the answer to a question, an imported item, a text that replaces duplicates, a version in a conflict, or why something is on hold. An entry that is open in the list also has **Rewrite** beside **Replace**, which starts it at once. Both are there if you have the [text model](#drafts-by-a-text-model). It takes 5 to 20 seconds.

![A suggested text for a decision](images/rewrite-text.png)

- The **Suggested text** appears in a frame. **Use this text** puts it into the field, where you can still change it, and the frame goes away. **Back to my text** then brings yours back. **Keep my text** only closes the frame. Nothing is saved before you save.
- Here you get a text even if it isn't perfect, because you asked for it. So compare it: what differs is marked, a line names each number, date or file that is missing, and another warns if words such as "not", "only" or "must" are gone or new.
- Questions can't be rewritten, because the model answers them instead.

#### Drafts by a text model

If you said yes to the text model in [setup](install.md), Ministral 3 3B can write one text for each suggestion. It needs about 3 GB of memory while it works, so it starts only when you open **Topics** and there is something to write. A text takes about 10 to 30 seconds without a graphics card. You see how many are still to come. Each one appears by itself, unless you have ticked something: then choose **Show what is ready**.

- A mark says where each suggestion is: **Being rewritten**, **Suggested text** by Ministral 3 3B, or **Not rewritten, only put together**. The last one has all old texts one below the other, so its button says **Accept as it is**.
- Texts that an older version wrote are written again. The old texts stay beside it, and what only one side says is marked, sentence by sentence.
- **Missing in the new text** lists the numbers, dates, issues, files and names that got lost, and **Only in the new text** those that weren't there before. If nothing did, a line says so.
- The reasons aren't written by the model. MemorAIse! puts them together, each sentence once.
- **It can have mistakes**, such as a rule that became stricter. Compare it before you accept. In **Edit** you can change it, or take the old texts instead. For other topics that you choose there, **Write one clear text** makes a new one.
- If the texts may contradict each other, there is a warning, and you see all of them instead.
- Under **Group in an area**, it writes a name where no common one fits. That is marked too.

The same model can also [rewrite a text](#rewrite-a-text-while-you-edit-it) that you are editing, and [the reason](#why-you-drop-something) when you drop something.

Some suggestions are wrong, and some topics are missed. [How well it works](how-it-works.md#topics-that-could-be-one)

## On a phone

<img src="images/phone-dark.png" alt="The dashboard on a phone in dark mode" width="375">
