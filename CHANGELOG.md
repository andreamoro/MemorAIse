# Changelog

All notable changes to MemorAIse! The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). New changes go under Unreleased until they get a version number.

## [Unreleased]

### Changed
- The comparison no longer repeats the example and the picture that the README has.

## [0.76.2] - 2027-01-01

### Added
- A project's Settings have a part **About MemorAIse!**, with your version and links to MemorAIse! on GitHub, its discussions and the form to report a bug. The form opens with the version filled in, and nothing else is sent.

### Changed
- The introduction video plays inside the README on GitHub.
- New pictures of the page with the duplicates and of most parts of the Settings in the guide.

## [0.76.1] - 2027-01-01

### Added
- Setup can install MemorAIse! without a search model, also with `--search none` (`-Search none` on Windows). Nothing is downloaded for it then. Search goes by words only, only equal texts count as duplicates, and there are no possible overlaps and no suggested topics.
- On the page with the duplicates, every group has its own buttons: **Keep this text** makes it the current entry at once, **Save for later** leaves one text under Imported, and **Keep both** gives each its own topic. Where a current entry says it already, you can keep it, replace it with the imported text, edit it, or keep both. The page then goes on with the next group.
- What you write there stays when you settle another group or reload the page, as long as the browser tab is open.
- In setup, 0 goes one step back in every question below the first menu. If you changed settings that are not in use yet, it asks before it drops them.
- At the end of an installation, setup says what connecting a project to GitHub gives, that it is optional, and where to do it.

### Changed
- The text that stays is marked **Stays**, the others **Will be removed**. The marks follow when you choose another one. The coloured line beside a text now stands only there, no longer beside the first text on other pages.
- The button for all ticked groups is called **Remove selected duplicates**.
- Setup says what the two local AI models are for before it asks, that they are optional and run on your own computer, and how large each is.
- The README and the install guide explain llama.cpp, the models and the GitHub connection.

### Fixed
- "May contradict" came up when a "not" stood in another part of the sentence, about something else. Of 32 made-up pairs that say the same, one is still marked, before 5 (EmbeddingGemma) and 7 (built-in model). Of 34 that do contradict each other, 31 and 30 are found, before 28 and 26. Choose **Look again** to check a stored list anew.
- The note beside it said that both sentences are in the text below, also when only one was.
- With `vectors = false`, the Projects page warned that no search model is available and that MemorAIse! keeps trying, and Reduce topics that it still reads the topics. Both were wrong, because it was switched off on purpose.
- Choosing a model in the setup had no effect if `vectors = false` stood in the settings.

## [0.76.0] - 2027-01-01

### Added
- An agent whose connector is too old can't use the server any more until it is updated. It tells you so, with the command to run. Nothing it tried to save is lost silently: it hears that it wasn't saved, and to save it again after the update.
- Each release decides which connectors it still accepts (`OLDEST` in `server.py`), because most releases change nothing between agent and server, while a single one can. This one accepts 0.67.0 and newer. Since 0.67.0 a computer updates itself, and it still does so when it is refused. So you see the message only on computers with 0.66.0 or older, or where the update failed.
- The connector tells the server its own version.
- On the list of duplicates, the text that stays can get any topic of the project, or a new one. Before, only the topics of its group were offered. If the topic holds something else already, nothing is replaced: the text waits under **Clashes**, and the page says so.

### Changed
- The topic dropdowns for a new entry, for an imported item, and for merging imported items offer all topics, also those that only open questions or imported items have so far. Beside each stands whether it has a current entry or an open question.
- If a computer has to be updated, an agent in the middle of its work hears it only with your next message, when the computer has tried to update itself.

## [0.75.0] - 2027-01-01

### Added
- The list of duplicates is stored when you choose **Remove the duplicates** or **Look for duplicates**. It stays as it is, also after a restart, an import or a new decision, until you choose **Look again**. What you settle leaves it. The page says when the list was made, and how many imported items came or changed since then.
- The list of duplicates has pages. Its button then says **Remove the duplicates on this page**, and settles only what is ticked there.
- A question on a topic that has a decision can be closed with one click: **The current decision answers it**. If you answered a question on that topic before, it says so and when.

### Changed
- A new search for duplicates needs the search model only for texts that are new or changed. Opening the page, or the Decision tree, compares nothing any more.
- After duplicates are removed, the page stays on the list, so that you can go on with the next ones.
- Groups that are only about the same thing, and so have no tick, are at the end of the list instead of the start.
- An imported question on a topic where you answered a question already is under **Clashes**, with the current decision.
- The page is drawn again when you come back to its browser tab, unless you are in the middle of something. So what was answered elsewhere no longer stands there as open.

### Fixed
- An answered question came back as open when an agent asked it again in the same words, but under another topic, in words that it had before the answer, or after its decision was merged into another topic. It was on Questions again and on Work. Now it stays closed, and the agent hears the answer at once. Those that are open again from before are closed at the next start, and stand under **Closed** with the topic of the answer. No answer was lost, but a second one under another topic could contradict the first.
- An imported copy of a question went on waiting after the question was answered. In the same words, it now goes to **Dropped imports** by itself, older ones at the next start.
- On Work, a question whose answer waits under **Conflicts** looked like one that nobody had answered. Now it says so, with a link.
- After **It isn't on hold**, Work asked again as soon as an agent repeated the question or added to the note that says so.
- A group of duplicates of which a text was changed meanwhile could be replaced with a text made from the old one. Now it says that it changed, and has to be compared again.

## [0.74.0] - 2027-01-01

### Added
- The version of the running server is at the bottom of every page once you are signed in.
- Where texts stand side by side, the words that only one of them has are marked: on the cards of possible overlaps, in conflicts, and for imported items with the same topic.

### Changed
- On a card of possible overlaps, the sentences that belong together are underlined. Before, they were marked in yellow, which now shows the words that differ.

## [0.73.0] - 2027-01-01

### Changed
- The page Questions shows one part at a time, and a menu on the left lists them with their numbers: **Important**, **Agents' questions**, **Imported**, **Clashes**, **Duplicates**, **Probably over**, **Closed** and **Dropped imports**. Before, they stood one below the other. The areas are below that menu.
- The search and the filters look in all parts at once, and the numbers in the menu say where something was found.
- The dropdown **Open / Closed** is gone, because **Closed** and **Dropped imports** are in the menu now. Old links to them still work.

## [0.72.1] - 2027-01-01

### Changed
- The pictures in the guides show the dashboard as it is now.

### Fixed
- The page Conflicts no longer fails when two topics that were kept apart before 0.72 are brought back with **Suggest again**.

## [0.72.0] - 2027-01-01

### Added
- A search field on the page Questions narrows the list while you type. It looks in the topic and the whole text of questions and imported items, and works together with the areas and the filters.
- The sentences that made two decisions a possible overlap are marked.
- If a decision that you kept comes up again beside another one, the card says beside what you kept it, and when. Before it is merged or retired, the window says so once more.

### Changed
- Possible overlaps: decisions that are paired through one another stand on one card. You choose **Keep**, **Merge** or **Retire** for each, and one button does it all. The line beside it says what will be current afterwards. Before, each pair had its own card, so a choice on one could take away what you had just kept on another.
- Two decisions are a possible overlap only if single sentences of theirs are close, not if only the whole texts look alike. In five made-up projects there is 1 false alarm instead of 20 with EmbeddingGemma, and 40 of 53 overlaps are found instead of 39. The built-in model has 1 instead of 13, and finds 27 instead of 31. The pairs that are open now are checked again with this rule.
- What you keep doesn't come back after an edit that leaves the marked sentences alone.
- After you edit a decision on the page Conflicts, it shows at once what still overlaps.
- New data version 34. Older data is updated at the first start, after a backup.

## [0.71.1] - 2027-01-01

### Added
- A question that agents ask again stays one, and a small label says how often it was asked, such as **Asked 3 times**. Only the times are kept, not the text again. The question and its options have to be exactly the same. What the agent recommends or assumes after them doesn't count. It works for the same question on another topic too.
- **Rewrite clearly** is also below the answer to a question, a suggested text that you edit, the texts on the page with the duplicates, and the reason for a hold.

### Changed
- Open questions that were kept several times are put together at the start of the server. If two topics have the same one, the newer is under **Closed**, with the reason.
- New data version 33. Older data is updated at the first start, after a backup.

### Fixed
- Every dropdown to choose an area offers all areas of the project, also those that only open questions, imported items or conflicts have so far. Before, the answer window showed none in such a project.
- The answer window has the area of the question or its topic chosen already.
- The 0 at the bottom left of the graph on the Quick start is no longer cut off.

## [0.71.0] - 2027-01-01

### Added
- An open entry in Agent Memory shows its area, also if it has none, and you can change it right there. The entry stays open where it is, and says where it went. Before, only the page Areas could do that.
- On the page Areas, **Show more** opens a text that is cut off, with its reason. In Agent activity it does so for questions and for versions that were not saved.
- A question brings its context: what it is about, and options written as the decision that is saved if you pick one. An agent whose question doesn't is asked once to write it again. **What the agent wrote with it** shows the text around the question. For that, up to 3,000 characters of a message with a question go to your server.
- **Ask an agent to explain it** at an older question that doesn't say what it is about. The next agent looks it up and asks it again with its context.
- If an option is only a word or two and the text model is installed, a click lets it write the decision.
- In the Decision tree, a click on the text of an imported decision that isn't kept yet opens it in its place, with why it was made and where it was found. Before, the text was cut off after two lines. **Edit** and **Drop** now stand beside **Keep**. **Show more** opens every other text there that is cut off too, such as a long question under **Stuck**.
- **Not kept yet** says when two of its decisions say nearly the same, or when a current entry says it already. **Compare them** shows the texts side by side, with one text for both, and leads back to the Decision tree.

### Changed
- The answer window shows the field **Decision**, with exactly what is saved in Agent Memory. A click on an option fills in the decision only, no longer the question with it. Afterwards the page says where the decision is, with a link.
- An answer that says nothing by itself, such as "Yes", is refused, in the dashboard and from agents.
- New data version 32. Older data is updated at the first start, after a backup.

### Fixed
- Names between backticks, such as `settings.py`, no longer disappear from the questions of agents.
- After a click on **Keep** under **Build next**, the page says what was kept.
- On the page Areas, the tick box stands beside the topic again, and not on a line of its own above it.

## [0.70.0] - 2027-01-01

### Added
- The Quick start sums up the project: what waits for you, a graph of the last 30 days with agents and people in two colours, and the current decisions by area.
- On the page Agent activity, a bell marks what waits for you, such as a question to answer or a conflict to settle, and leads there. **Show only these** leaves only those.
- An introduction video at the top of the README.

### Changed
- The page Activity is called **Agent activity** and shows only what agents did and wrote, no longer what people change in the dashboard. New there are the questions they asked, versions that were not saved, work they took on, and what they sent from their own memory.
- Its graph has a line for each agent and a square for each day of four weeks, with arrows to earlier ones, instead of one year for all together. It starts with every kind, not only decisions.
- What an agent sent from its own memory counts on the day that it was sent, no longer on the day that somebody kept it.
- The README, the comparison and the guides speak as one person, because one person makes MemorAIse!
- The README shows a plain list of projects. The picture with a group of projects is only in the guide, where it is explained.

### Fixed
- In the lists of Agent activity and closed questions, the time stands at the right and the text below it again. Since 0.68.0 they ran into each other.

## [0.69.2] - 2027-01-01

### Changed
- The pictures in the guides show the dashboard and the connect command as they are now.
- Bugs go to the issues on GitHub, and ideas and questions to the discussions. The README and the form for a new issue say so.
- What belongs to no area is called **No area** everywhere in the dashboard. Before, it was also "Whole project" and "Without an area", and on the Areas page "Move to: Whole project" looked like a move to another project.

### Fixed
- On the Areas page and for imported items, no place is chosen beforehand, and **Move** waits until you choose one. Before, entries with no area "moved" to where they were already, and the page said that they had moved.
- After a move, the page counts only what really moved, and says how many stayed where they were.

## [0.69.1] - 2027-01-01

### Changed
- A picture and a sentence in the dashboard guide, and a test, have another made-up example.

## [0.69.0] - 2027-01-01

### Added
- A small GitHub logo with the number beside each question and imported question whose issue is still open. It leads straight to the issue.

### Changed
- A question closes by itself once all the GitHub issues that it belongs to or names are closed. Imported questions that you haven't kept yet do so too. They stand under **Closed** with the reason, and **Open again** brings one back with a star, so that it stays.
- A question stays if one of its issues is open or not known, if it has a star, if its answer waits under **Conflicts**, or if an agent asked it after the issue was closed. Decisions are never touched.
- The descriptions of the commands, such as `/add-memory`, start with "MemorAIse! - ", so that you can tell them from your own. Connected folders get this by themselves.
- An imported item has no window any more when you edit it. The pen opens it in its place in the list, and **Cancel** closes it again. **Edit it first**, beside the current entry, does the same.
- If you click away while you change its text, the page says once that it isn't saved.
- The frame with the suggested text goes away when you choose **Use this text**, everywhere that **Rewrite clearly** is. **Back to my text** then stands beside **Rewrite clearly**. **Keep my text** closes the frame without using it.

### Fixed
- The buttons of two imported versions side by side stand at the bottom, on one line, also if one text is longer.

## [0.68.1] - 2027-01-01

The first version on GitHub.

### Added
- SECURITY.md says how to report a security problem, what MemorAIse! protects and what it doesn't. Problems and ideas go to the issues on GitHub, with a form for them.
- The README says what to know before you rely on it, such as what wasn't tested.

### Changed
- Setup installs and updates from GitHub, also with one command and without downloading the folder first. The README and the installation page start with that.
- `MemorAIse.toml` has the address of the repository for updates. A server from before asks for it once, and Enter takes the address on GitHub.
- Five pictures in the guides and some tests have other made-up texts.

## [0.68.0] - 2027-01-01

### Changed
- A decision, note or mistake has no window any more. A click opens it in the list, and a second click closes it.
- An open entry has tabs. The first has only its text, and what it waits for if it is stuck. **Why** has the reason and who wrote it, **Issues** the GitHub issues, what it depends on and **Hold**, and **History** the earlier versions and **Retire**.
- The buttons of an open entry are smaller, each with a glyph, and always on one line at the end of the tab.
- **Replace** turns the text into a field in the same place. To change the kind of an entry, use **Add entry** with its topic. To change its area, use **Areas**.
- The name of a decision on another page, such as the **Decision tree**, leads to it in **Agent Memory**. The **Back** button of the browser takes you back. Addresses that you copied before still work.
- If you leave an open entry while you change its text, the page says once that it isn't saved.

### Added
- **Rewrite**, beside **Replace**, suggests a clearer text at once, if the text model is installed. Nothing is saved before you save.

## [0.67.0] - 2026-12-31

### Added
- The connected folders are brought up to date by themselves. You no longer run the connect command in each project's folder after an update.
- On the server's own computer, setup does it at the end of the update. It lists each folder with a tick or a cross and the reason, and says what happens on the other computers.
- Another computer updates itself when an agent opens there or gets a message, all its folders at once and beside your work. The next agent tells you so in one sentence, with what failed and what to restart. If it doesn't work, the agent asks you to run the command, as before.
- **Computers with 0.66.0 or older need the connect command one last time**, in any one of their connected folders. That run updates the others too. Not on the server's own computer, where setup does it.
- The agents that you chose for a folder stay as they are, and disconnected ones stay disconnected. Folders that were moved or deleted are skipped.
- A computer takes new files only with a proof that they come from the server that allowed it. A computer that was only connected with a downloaded file can't check that, so it still needs the command.
- **Probably over** on the Questions page: old questions about one step of the work, such as "Should I correct the two spelling mistakes before it goes live?", and those whose issue is closed. Look at them and drop them in one step.
- A question that was dropped can be opened again, under **Closed**.
- **Rewrite clearly** is in every window where you add or change an entry, an imported item or a version in a conflict, if the text model is installed. The suggested text appears in a frame, with what differs marked and a warning if words such as "not" or "only" are gone or new. Use it, change it, or go back to yours. Nothing is saved before you save.
- The window of an imported item says if others have the same topic, and leads to **Merge into one**.

### Changed
- The window of a decision is short. A green tick says that it is in use and that you don't have to do anything. **Close**, **Replace** and **Retire** are in one row, and the rest is behind **More**. Earlier versions are folded away.
- If a decision waits for something, that window shows it at the top, with the button that settles it: **Answer**, **It still holds** or **Lift the hold**.
- **Merge into one** writes one text by itself when it opens, for imported items and for possible overlaps. If you type first, your words stay.
- A field for a text is as high as its text, up to 12 lines.
- Agents are told to mark only questions whose answer still guides somebody in a month, with examples. The reminder at the end of an answer says the same, and no longer comes for a question such as "Shall I merge this now?".
- If a question about one step of the work arrives anyway, it is closed at once, and no agent hears of it. The server goes by the words, so it misses some.
- If you answer such a question in the chat, the agent closes it without saving a decision.
- **Remove the duplicates** turns gray while the texts are compared, and one line beside it says why it takes a while. If it fails, the button is back. The same goes for every other button that starts something. Pressed twice, the texts are still compared once.
- The README and the comparison are built around who decides: outdated saves are refused, you settle disagreements, questions are in one list, and claims and the build order show who builds what. The comparison has a section next to ai-memory, and now includes Agent Memory for Paseo, Regia, Project Brain, Paseo and Orca.

### Removed
- **Changed lately** on the Decision tree. **Activity** shows what changed.

## [0.66.0] - 2026-12-31

### Added
- An agent that is working hears your answers and other changes while it works, not only at your next message. It checks after a tool it used, at most every half a minute, in Claude Code, Qwen Code and Vibe. If nothing changed, nothing is added.
- If the agent asked the question itself, it is told to check what it did since then, to put right what doesn't fit, and to tell you. It hears such an answer at the latest before it finishes. The same goes for a question that you drop.
- If a question names its options as (a), (b) and so on, the window for the answer shows them as buttons, with the recommended one marked. A click writes the answer, which you can still change. Nothing is saved before **Save answer**. Agents are now told to write options that way.
- Run the connect command once in each project's folder for this. The agent asks you for it.
- **Clearer texts** in the Settings, under **Topics**: for a topic that stands alone, the text model suggests a clearer text in a frame named **Suggested text**, beside the text now. Accept it, edit it first, or keep your text. Nothing changes before that, and the old text stays in the history.
- It starts when you open the list, reads only long sentences, 10 at a time, and never asks again about a text that you kept. If the new text lost something or is hardly clearer, nothing is suggested. That is so for about three of four.

### Changed
- The text for merged topics has the same name and frame, **Suggested text**.
- The window for an answer says what happens with it, and when the agents hear it.
- That window has no **Why** field any more. If there is a reason, write it in the answer. Agents can still give one.

### Fixed
- The area chosen in the window for an answer was ignored. Now the decision goes there.

## [0.65.0] - 2026-12-31

### Added
- When an update of the server needs the connect command again, the agent tells you, with the command to run and what is missing until then. It says so once in each session, also in one that is open already, until you ran the command in that project's folder. Other updates say nothing.
- This also works on computers that were connected with 0.34 or newer. After this update each of them asks once, because the server doesn't know yet what they have.

### Changed
- The parts of a page are in a menu on the left, the same on **Decision tree**, **Work**, **Settings** and **Backups**. On a phone it is above the content.
- **GitHub issues** has three plain actions: **Link to #14**, **Drop GitHub suggestion** and **Unlink**. Suggestions and links are on one page. "Pair" and "Leave out" are gone.
- An issue that you drop is never suggested for that topic again. Before, it came back when the decision changed.
- An issue is no longer suggested, or linked by itself, because its number is in a decision's reason. There it is often only an example.
- On the Decision tree, one short sentence with a link says that the open questions have to be validated. It replaces the box about imported items.
- "Last synced with GitHub at ..." stands at the end of the page. If GitHub can't be read, the warning is at the top.

### Fixed
- In 0.64.0, **Areas** and **Group in an area** drew themselves again without a stop, so ticks and open lists were lost.

## [0.64.0] - 2026-12-31

### Added
- A mark on each suggestion says **Being rewritten**, **Rewritten by Ministral 3 3B**, or **Not rewritten, only put together**.

### Changed
- **Merge into one topic** shows one clear text for each suggestion instead of the old texts one below the other. The text model Ministral 3 3B reads them and writes it by itself when you open the page. Texts it wrote before are written again. There is no **Write drafts** button any more. Without that model, the page says how to get it.
- The whole text is in sight. It no longer scrolls inside a small box.
- What only one side says is marked sentence by sentence, so that a number that moved to another rule shows too. Numbers, dates, issues, files and names that got lost or came in are listed. If there are any, the model tries once more first.
- The reasons of merged topics are put together with each sentence once, and the files where they were found in one sentence at the end.

### Fixed
- Topics about different things are no longer put together only because they all name the same program or its files.

## [0.63.0] - 2026-12-31

### Added
- **Remove the duplicates** also finds imported items that say the same under different topics, such as `robots` and `robots-txt`. They are one group, and you choose the topic for the text that stays. It also finds what a current entry on another topic says already.
- If two topics are only about the same thing, their group is there without a tick.
- **Look for duplicates** is on **Questions** also when no topic is there twice.
- An imported item that differs from the current entry shows what that entry says, also in the closed line. Open it to see both side by side with the differences marked, and choose **Keep the current entry** or **Replace it with this one**. Before, it only said that there was a difference, and the check mark sent it to Conflicts.

### Fixed
- The same sentence with its parts in another order, such as "after 3 errors, wait" and "wait after 3 errors", no longer counts as a contradiction.

## [0.62.0] - 2026-12-31

### Added
- **Step 1**, **Step 2** and so on in the tree say in which order to build. Those with the same number can be built side by side.
- **What the labels mean**, below the tree, explains each label.
- An agent can suggest what has to be built first, with the new tool `suggest_order`. The page has the sentence to give to the agent. You accept or leave out each one. Run the connect command once on each computer, so that agents may use the tool without asking.

### Changed
- **Pairs with GitHub issues** is no longer a page of its own that looked like the Decision tree. It is the tab **GitHub issues** there, and the other tabs stay in sight. The old address opens the Decision tree.
- Each decision is there once, with its suggested issues below it. Before, its text stood below every issue and looked like the issue's.
- Far fewer issues are suggested. Everyday words such as "open" or "asked" no longer count, most of what an issue's title says must be in the decision too, and a closed issue is suggested only if the text names it. Suggestions that don't meet this are gone.
- The Decision tree opens on **Dependencies** if there are any, otherwise on **Build next**. Its tabs are above everything else.
- A dependency is suggested only if a text, an issue on GitHub or an agent says that one comes first. Naming another decision is no longer enough, and both need an open issue, as nobody builds a rule. Suggestions that don't meet this are gone.
- The buttons say **Accept** instead of "Keep both and connect", with a sentence on what it leads to: which decision then waits for which, and which imported ones are kept.

## [0.61.0] - 2026-12-31

### Added
- **Remove the duplicates** on **Questions** settles everything that was imported several times, on one page and with one button. The longest text of each topic stays. If another one says something that it doesn't, that sentence is added and marked. If two texts may contradict each other, they come first with a warning. You can change every text before, and undo it after.
- What a current entry says already goes too.
- Imported items with the same topic stand together on **Questions**, and one click settles them: **Keep this one** drops the others, **Keep both** gives each its own topic, and **Merge into one** makes one text of them, with a draft if you have the text model.
- Each group says why there are several, such as "Same file, CLAUDE.md, read by claude-code on laptop and desktop".
- At every start of the server, imported items with the same topic, kind and text go to Dropped imports by themselves, except one. Capitals, spaces and punctuation don't count.
- When an agent imports its memories, it skips the project files, such as `CLAUDE.md`, that were imported before and are still the same. For this, run the connect command once on each computer.

### Changed
- **Keep** for several items keeps those that are clear. Those with the same topic go on waiting, and a sentence says so. Before, it refused all of them.
- An agent can't send two different items under one topic any more. It hears that it should leave the second out, or give it a more precise topic.
- **Same topic twice** is no longer a mark on a line, because the group shows it.

## [0.60.0] - 2026-12-31

### Added
- The admin can delete backups on the **Backups** page: one with its trash can, or several that are ticked. It asks first, and warns if no other backup would be left. The server starts `delete-backup.sh` for it in a process of its own, so a slow disk or NAS doesn't hold it up. If a file can't be deleted, its line says why.
- **Delete old backups** deletes at once what is older than the days to keep in the settings. It says first how many go, from when they are and how much space that frees. The newest automatic one and the newest one from before an update stay, and so do those made by hand or before a restore.
- The list also has the copies from before an update or a restore when they are in another folder than the automatic ones.

### Changed
- The **Backups** page has two tabs, **Backups taken** and **Settings**. The backups are in pages, and all are listed instead of the newest 100.
- Only backups that MemorAIse! made are listed. Other databases in the same folder, links and the database in use are left out.

## [0.59.0] - 2026-12-31

### Added

- **Settings > GitHub** shows what the saved token can do. A permission that it has gets a green tick and is folded away, and only one that is missing stays open, with its link. If GitHub no longer accepts the token, the tab says so there.
- MemorAIse! finds this out when you connect, with **Check GitHub now**, after a start and about once an hour. GitHub doesn't say what a token may do, so MemorAIse! sends a request for a label without a name. GitHub always refuses that, so nothing is ever created, and the kind of refusal shows whether the token may write.

### Fixed

- A message that the label on GitHub could not be changed goes away when there is nothing left to change.

## [0.58.0] - 2026-12-31

### Added
- The **Decision tree** suggests what depends on what, from the texts of the decisions and of their GitHub issues, and says why. One click connects one or all of them. Nothing counts before.
- Imported decisions that you haven't kept yet are in the tree too, marked **Not kept yet**. **Keep and connect** does both at once. Agents still don't see them before.
- The page says how many imported items wait, and leads to them.
- **Choose what depends on what** is right on the Dependencies tab.

### Changed
- An imported decision that names exactly one GitHub issue belongs to it as soon as you keep it.
- The data version is 29. The first start updates the database, and the issues are read from GitHub once more.

### Fixed
- A project without a kept decision showed no tabs on the Decision tree page, so the new page couldn't be recognised after an import.
- A page that was open during an update went on with the old style and script. It now loads the new version by itself, at the next page you open in it.

## [0.57.0] - 2026-12-31

### Added
- **Questions** starts with what matters most. A question that holds up other work comes first and says why, such as **Somebody works on #21** or **Holds up 3 decisions**. MemorAIse! works this out from the dependencies, the issues and who builds what, without an AI.
- Imported items that clash with something stand together above the others: those that differ from a current entry, whose topic has another question, or that have the same topic twice.
- A star marks a question or an imported item as **Important**, and puts it at the top of the page. For several imported items at once, tick them and choose **Important**.

### Changed
- On a phone, the buttons beside an imported item stand two by two, so more of its text fits.
- The data version is 28. The first start updates the database.

## [0.56.0] - 2026-12-31

### Added
- A decision can depend on others. It waits under **Stuck** until their GitHub issues are closed, and then moves to **Build next** by itself. A decision without an issue is a rule and counts at once.
- The **Decision tree** has a fourth tab, **Dependencies**, which draws what comes first and what needs it.
- **Check again:** when a decision changes or is retired, those that depend on it have to be looked at. **It still holds** confirms one.
- Set the dependencies in the window of a decision, or let an agent do it: `save` has `depends_on`. Agents hear what a decision waits for, at every start and when they claim its issue.
- If GitHub says that an issue is blocked by another one, that counts too. It is only read, and needs a token.

### Changed
- The data version is 27. The first start updates the database.

## [0.55.0] - 2026-12-31

### Changed
- The **Decision tree** says what to do about your decisions, instead of listing them all once more. It has three tabs. **Build next** has those whose issue on GitHub is open and free. **Stuck** has those that wait for your answer or are on hold, and you can settle them there. **Changed lately** has those that took the place of another one in the last 30 days.
- All decisions are in **Agent Memory**, as before. The window of a decision now also says whether each of its issues is open or closed, and what it replaced on another topic.
- A decision whose issue somebody is building, or that has an open question, no longer counts as one that can be started. **Decided, not built yet** is now **Build next**, and its old address still works.
- Quick start describes the new page.

## [0.54.1] - 2026-12-31

### Changed
- In the bar of a project, the name opens beside its icon when the mouse or the keyboard is on it, instead of in a label below. The icons on its left stay where they are.

### Fixed
- In a window between 740 and 800 pixels wide, the bar at the top was wider than the page.

## [0.54.0] - 2026-12-31

### Added
- An imported item says **Same topic twice** if another one in the list has the same topic.

### Changed
- The window that edits an imported item has **Save and keep**, which also takes it off the list. **Save for later** saves only the changes, as **Save changes** did before.

## [0.53.1] - 2026-12-31

### Changed

- **Save** is off as long as there is nothing to save, in the project's GitHub settings, the brief and the backup settings. It comes on when something differs, and goes off again when the change is undone. The text beside it says that all is saved, and for GitHub to which repository the project is connected.

## [0.53.0] - 2026-12-31

### Added
- What was imported once into a project never comes in twice, whichever agent, computer or file brings it, also after you edited, answered, replaced or dropped it. MemorAIse! keeps a fingerprint of every imported text. For items from before this version it can use only the text as it is now.
- When a list was imported and nothing from it waits any more, the import and the Settings say that you can delete the file. MemorAIse! never deletes it.
- Agents hear at every start that MemorAIse! is the only place for what is worth remembering about the project, and for open questions, and not their own memory or lists such as `TODO.md`. If you ask for such a file, they still write it.
- Three answers in the Frequently asked questions: importing twice, deleting the file, and the agents' own memories.

### Changed
- If a file has more than 200 new items, import it once more for the rest. You no longer have to split it.
- The data version is 26. The first start updates the database.

## [0.52.0] - 2026-12-31

### Added
- **Possible overlaps:** edit either of the two decisions with the pen beside its topic, or merge them into one with a text that you can edit.
- **Write a draft**, with the optional text model, makes one text of the topics you merge. It is in that window, and in **Edit suggestion** in the Settings.
- **Conflicts:** change the text or the reason of a version before you use it. It is then saved in your name.

### Fixed
- Drafts by the text model no longer have Markdown stars that the old texts don't have.

## [0.51.0] - 2026-12-31

### Added
- Each computer has two flags, in the project's Settings, on the Work page and in Access: **Questions** and **Agent Memory**. They show what was imported from there. Click one to see which agent did it and when, or which one still has to. For a list imported before this version, only the day is known.

### Changed
- **Import from an agent** is always in the project's Settings, under **Import**. The button on **Agent Memory** still goes when every connected agent on every computer has done it, and its window names those that haven't.
- `/import-memories` ends with the files that the agent read, and how many of the items that wait came from each. If something was left out, ask the agent to do it again. It gets the topics that were sent before, so that it leaves them out.
- The Settings and the Frequently asked questions say what each import brings in, and what becomes of it.
- The data version is 25. The first start updates the database.

## [0.50.0] - 2026-12-31

### Added
- Dropping a question or imported items offers the **reasons used before** in the project.
- **Rewrite clearly** turns the reason you typed into one clear sentence, with the optional text model. You see your own words beside it, and nothing is saved before you confirm.
- Imported items can be dropped with a reason. It shows under **Dropped imports**.

### Changed
- Dropping imported items asks first, once for all that are ticked.
- The database has data version 24. Older data is brought up to it at the first start.

## [0.49.2] - 2026-12-31

### Changed
- The page **Entries** is now called **Agent Memory**. Its address stays the same, so old links work. A single item is still an entry.
- **Agent Memory** and **Questions** have the areas in a panel on the left, in place of the row of tabs that scrolled sideways. You can close it, and the browser remembers that. The search and the filters are in one line beside it. On a phone the panel is above the list, and closed until you need it.
- **Agent Memory** starts with all areas together. A search keeps the panel, which then says how many results each area has.
- One button, **New computer**, takes the place of **Connect a computer** and **Add computer**. Adding one by hand is below its command.

## [0.49.1] - 2026-12-31

### Added
- An agent that was chosen and could not be connected stays on the list. The Access page shows it with the reason and the command that repairs it, and the next run of the connect command tries it again by itself.
- If an agent's settings file is only read-only, the connect command asks whether to make it writable, and goes on after a yes. A file of another user is never touched: there it gives the command.
- `setup.sh agents` lists the agents in a connected folder, to connect or disconnect them by number. `setup.sh connect qwen` and `setup.sh remove qwen` do the same by name. In PowerShell: `-ChooseAgents`, `-Agent qwen` and `-Remove qwen`.
- More answers in the Frequently asked questions: an agent that isn't connected, empty files in `.claude`, the code for a new folder, and agents that write at the same time.

### Changed
- No python command is left to copy, neither in the output nor in the guides. Everything about agents goes through setup.sh or setup.ps1.
- If the connect command can't finish one agent, its first line says so by name, such as "✗ Claude Code was not updated". The agent's own line has the short reason, with the file's place in the folder, and the next step is the one command that solves it, where there is one.
- The database has data version 23. Older data is brought up to it at the first start.

### Fixed
- If `.claude/settings.local.json` in a project can't be written, Claude Code still gets its hooks and commands. Only its questions for approval stay.
- The agents that worked are "up to date" the next time, also if another one failed.

## [0.49.0] - 2026-12-31

### Added

- The token's permission on GitHub decides what MemorAIse! may do there, and the **GitHub** tab in the project's Settings shows which one gives what. **Issues: Read-only** shows the issues, and a label "on hold" on GitHub counts here. **Issues: Read and write** does the same, and a hold that is set here puts the label "on hold" on the issue on GitHub. Lifting it takes the label off. Both have a link that opens GitHub with the permission filled in.
- If the chosen token can only read, MemorAIse! says so when you save, and how to change it. If GitHub fails later, the hold counts here anyway, the pages say what went wrong, and the next check tries again.
- The FAQ says which permission the GitHub token needs.
- Nothing else is written to GitHub, and a label that somebody else set is never taken off. If somebody takes off a label that MemorAIse! set, the issue stays on hold here and the page says so.

### Changed

- Connected projects keep only reading until the admin chooses otherwise.
- The database has data version 22. Older data is brought up to it at the first start.

## [0.48.0] - 2026-12-31

### Added
- **Missing an agent?** beside each computer on the Access page: choose the agents there, and get one command that connects or updates only those, without asking again.
- **Questions** has a filter for the AI model that asked or found something, beside the one for computers.

### Changed
- The bar of a project shows icons. The name appears with the mouse or the keyboard, and the page you are on keeps its name. On a phone and in a narrow window the names stay, and the bar scrolls sideways.
- **Access** is one list. The computer you are on comes first, marked **This computer**. The two **More** menus are now buttons with icons. The dropdown that chooses computers shows only if there are more than four others.
- The project brief is written in its tab in the Settings, without a window. If you leave with text that isn't saved, the page says so first.
- **Entries** begins with the areas. The search and the buttons are in one line below them.

### Fixed
- **Compare with Lance** failed since 0.44.0.

## [0.47.5] - 2026-12-31

### Added
- **On hold.** Put an issue on hold with a reason, in the Decision tree, on the Work page, at a question or at an entry, or tell an agent to do it. Until you lift it, no computer gets a claim on it, not even with `take_over`. Agents hear of it when they start, and open sessions at your next message. The reason and **Lift the hold** stand wherever the issue appears.
- The Work page and the Decision tree have a list **On hold**. **Decided, not built yet** and **Not started** no longer hold what is on hold.
- An open issue with a label such as `on hold` on GitHub counts as on hold here. MemorAIse! still writes nothing to GitHub.
- Texts that say that an issue is on hold, while nothing stops an agent, are found and shown. You choose **Put on hold** or **It isn't on hold**. Nothing changes by itself.
- New tool for agents: `hold`.

### Changed
- The Decision tree and the Work page follow GitHub by themselves every 5 minutes, now also new titles, labels and states of closed issues. They say when GitHub was last read, and an open page draws itself again when something changed.
- **Check GitHub now** is in the project's Settings, under **GitHub**, and reads everything again. It takes the place of **Scan GitHub** in the Decision tree and of the button on the Work page.
- Data version 21. Older data is updated at the first start.

## [0.47.4] - 2026-12-31

### Added
- A first-time project can be created right where you allow its folder: **Create a new project**, with the folder's name filled in. Only the admin can do this, as before.

### Changed
- In a folder without a project the connect command says that the folder is new, and connects it when you press Enter. The folders that have a project come after that.
- A new folder on a computer that is allowed already is shown as a new folder, in the terminal and in the dashboard, and no longer as a computer that wants to be allowed.
- The connect command no longer says which version this computer had. It was the version of the small connect program, and looked like the server's.

### Fixed
- The Access page went on saying "Not connected yet" after a computer had connected, until you refreshed it. It stopped looking if you had just allowed the folder. It now always keeps looking, also after the server was away for a moment.
- A computer that was allowed under one address of the server, such as its IP address, could be asked for a code again under another, such as `localhost`. An entry from before 0.36.1 hid the approval.
- The connect command now also finds connected folders whose project file is new and has another address of the same server.

## [0.47.3] - 2026-12-31

### Changed
- `/import-memories` runs **once per agent**, no longer once per computer. After Claude Code you can still do it in Qwen Code on the same computer, because each has a memory of its own. Access, the project's Settings and the window of **Import from an agent** say which agents have done it, with the day, and which haven't. The connect command names those that haven't. The button goes when every connected agent has done it.
- An agent that imports gets the topics that other agents sent before and that still wait, so that it leaves them out. The same text is taken only once, also with other capitals, marks or another topic.
- For imports made before, MemorAIse! works out the agent from what it sent. If nothing of that is left, the import shows as not done, and you can run it again.
- The data version is 20. The first start updates the database.

## [0.47.2] - 2026-12-31

### Changed
- Every start of `setup.sh`, `setup.ps1`, `update.sh` and the connect command opens with the same two lines: "MemorAIse! ver" with the number, and where that version is. One function prints them, so they can't differ any more.
- The connect command says at a glance whether it worked: a green ✓ or a red ✗ with the result, a line for each agent, and at most one next step. Blank lines separate the parts, and explanations that are in the Help are gone. The first agent on a computer still gets the short list of commands to try.
- Adding or updating an agent on a connected computer no longer looks like connecting it again. In a folder without a project, the connect command says so before anything else, and offers the folders on that computer that are connected. Choose one, and it updates the agents there without a code.
- In your home folder the command offers the same list.

### Fixed
- If a computer was allowed for a project from the wrong folder, the project file in the right folder stopped working. The new access now goes into that file too.
- A computer connected with a downloaded project file was treated as a new one when it asked for another project, and could end up in the list twice. The dashboard now shows which computer asks. It still has to be allowed, because a project file is good for one project only.

## [0.47.1] - 2026-12-31

### Added
- **Frequently asked questions** in the Help: why an agent misses commands such as `/import-memories`, when to run the connect command again, what a topic and an area are, and why an imported item can name a computer that is newer than the decision.

## [0.47.0] - 2026-12-31

### Changed
- **Questions** is tidier: the explanation, then the areas, then one line with two dropdowns. One chooses **Open**, **Closed** or **All**, the other the computers. Imported items that you dropped are a third choice in the first one.
- **Import from a file** leaves the Questions page after the first import. It is always in the project's Settings, under **Import**.
- **GitHub** in the Settings has no window any more. The tab shows the token and the repository that are chosen now, and you change them there.
- **Topics** in the Settings shows the suggestions at once, without a button and another page. The text model, which needs about 3 GB of memory, starts only when you choose **Write drafts**.
- The suggestions for topics say what to do. The area to choose is at the top of each group. Tick only the topics that belong there: the button says how many go where, and the others stay as they are. The tabs are now **Merge into one topic**, **Group in an area** and **Left as they are**, and the page says what a topic and an area are.

### Fixed
- **Group in an area**, called Related before, no longer groups topics that only repeat the same names, such as a computer or issue numbers. They must have a subject in common too.

## [0.46.0] - 2026-12-31

### Added
- **Help** at the top right of the dashboard: this documentation, with its pictures, a list of its pages and sections, and working links between them. On a phone the list is a dropdown. Everything comes from your server, so it needs no internet, and it always fits the installed version.
- Setup installs the `docs` folder too, about 12 MB, nearly all of it pictures.

### Changed
- The drawing in How it works is a picture now, which the help and GitHub both show. It follows light and dark mode.
- On small phones the header is a little tighter, so that the link to the help fits.

## [0.45.1] - 2026-12-31

### Changed
- Setup opens with the name and the installed version on one line, and the folder on the next.

## [0.45.0] - 2026-12-31

### Added
- **Local models** in a project's Settings: each model, what it is for, and if it is installed, being downloaded with a progress bar, not installed, switched off or not answering. The page updates by itself.
- The Projects page also shows how far the download of Ministral 3 3B is, and number 8 in setup's list shows it too.

### Changed
- A project's Settings are in tabs: Brief, GitHub, Topics, Local models, Computers and More, which has the navigation bar and deleting the project. Each tab has its own address.
- Setup's questions and messages are short, and long ones are on several lines. The question for the text model lists what it needs, and then only asks "Use it?".

## [0.44.0] - 2026-12-30

### Added
- **Drafts in Reduce topics**, if you want them: the text model Ministral 3 3B writes one text for topics that say the same. The old texts stay beside it, with the words marked that only one side has. If the texts may contradict each other, there is a warning and no draft. A draft can have mistakes, and changes nothing before you choose **Accept suggestion**.
- Where no common name fits a group of related topics, the text model writes a name for the area, marked as its own.
- Setup asks if you want the text model, and says what it needs: a download of 2.15 GB, and about 3 GB of memory while it writes. The server downloads it in the background, and runs it with llama.cpp only while there are drafts to write. Turn it on or off later with number 8 in setup's list, or answer beforehand with `--text-model yes` or `no` (`-TextModel` on Windows). An update asks once and adds nothing without a yes.
- `program` under `[text_model]` in `MemorAIse.toml`. Versions before 0.44 refuse a settings file with this section.

## [0.43.2] - 2026-12-30

### Changed
- In the groups of related topics, the dropdown of areas has the suggestion on top and the rest from A to Z. The names in **Edit** are sorted the same way.
- An area is left empty if no name fits a group well enough, and the page says so.

### Fixed
- An area you have, such as `ui`, was suggested for topics that have nothing to do with it, only because it existed. Now it must fit better than every other name.
- In a small project, topics were called related although they only came from the same project. Two topics must now be nearer to each other than they are to the project's other topics.

## [0.43.1] - 2026-12-30

### Changed
- An imported item says where its text was found, not that it comes from there: "Found in a file on laptop (claude-code), imported on 30 Dec 2026". The file can be older than the computer. "In a file" is there only if the agent named one. This also counts for what you imported or kept before, and for what agents read.

## [0.43.0] - 2026-12-30

### Added
- With GitHub connected, the decision tree shows the issues of each decision with their titles, and whether each is open or closed.
- **Decided, not built yet** in the decision tree lists only the decisions with an issue that is still open. A closed issue is called closed, not built. The page says how many decisions have no known issue, as it can't tell for those.

### Changed
- When an issue is no longer open at the check every five minutes, the closed issues are read again too, so its new state is known without **Scan GitHub**.

## [0.42.0] - 2026-12-30

### Added
- An agent that imports what it knows gives the day of each decision, if its notes hold it. The dashboard shows it, such as "Decided on 3 Sep 2026". Agents read it too.

### Changed
- An entry or question kept from an import says so: "Imported from laptop (claude-code) on 30 Dec 2026. Kept by admin". Until now it looked like a new decision of that day, made on that computer. For those you kept before this version, the day of the import isn't known, so only the day you kept them is shown. Those from a file can't be recognised.
- The data version is 19.

## [0.41.0] - 2026-12-30

### Added
- The Settings show how many topics the project has.
- Reduce topics is a dry run. It says how many topics there are now and how many if you accept everything. Each suggestion shows the topics as they are beside the entry they would become. It counts only after **Accept suggestion**, for one or for several that you selected.
- **Edit** opens a page of its own for a suggestion. You choose which topics are in it, the name, the area and the text, starting from all texts or from one of them. **Save for later** keeps your changes without changing any entry.
- Each group of related topics comes with an area already chosen, so you can accept it at once. It is an area you have if the group is close to it. If not, it is a common name such as `storage` or `interface`, marked as new. Other names that fit are in the dropdown.

### Fixed
- In the groups of related topics, the buttons stand in line with the dropdown.

## [0.40.0] - 2026-12-30

### Added
- Each area has its own tab on Entries, with its number and its own pages. The row of tabs scrolls sideways if it is too long: with arrows, the mouse wheel, a finger or the keyboard. The address names the area. A search still looks in all areas.
- Questions can be filtered by computer, in a dropdown where you tick several, or all with one box.
- You choose the area of an imported item while you review it: in its window, or for several at once with **Move to**. A question keeps it for its answer.

### Changed
- Imported items that wait for you are open questions. They stand under **Open** on the Questions page, below what agents asked, and one number counts both, everywhere. The page "Choose what to keep" is gone, and its old addresses lead to Questions. What you dropped has a tab of its own there.
- The breadcrumb always ends with the page you are on, and the project's bar marks it, also for the pairs with GitHub issues and Reduce topics.
- An imported item says from which computer it was imported and when, so that it doesn't look like a decision of that day.
- The data version is 18.

## [0.39.0] - 2026-12-30

### Added
- Settings has **Reduce topics**. The local AI compares all topics of a project and finds those that are about the same subject. You choose which to merge, under which name and with which text. The new entry replaces the old ones, and they stay in the history.
- The same page suggests topics that could share an area, if EmbeddingGemma is used. What you leave as it is isn't suggested again unless it changes, and you can bring it back.

### Changed
- The data version is 17.

## [0.38.1] - 2026-12-30

### Added
- Setup and `update.sh` delete old backups at the end, and say how many. This includes the copies they make before each update, which were never deleted until now.

### Changed
- Backups are kept for 5 days, not 7. An update changes this for you if your settings still say 7. Another number that you chose stays.
- The newest automatic copy and the newest one from before an update always stay. Copies that you made by hand, and those that a restore makes, are never deleted.

## [0.38.0] - 2026-12-30

### Added
- Quick start, the first page of a project: what Questions, Decision tree and Entries are for, with an example. A tick there hides it from the navigation bar. A project then opens on Entries. The Settings bring it back.
- When you edit a proposal, you choose its topic from a dropdown with the existing topics, or create a new one. If the topic has a current entry, you see it, and what happens when you keep the proposal.

### Changed
- The brief is in the project's Settings, no longer on a page of its own. Addresses of the old page lead there. So everybody with access to a project sees its Settings now. GitHub and deleting stay with the admin.
- Questions, Decision tree and Entries say at the top what they are for.

## [0.37.8] - 2026-12-30

### Added
- Each entry, question and work item has its own address. It stands in the browser's address bar while its window is open, so you can copy it. Opening the address shows the same window, also after signing in.
- On the Work page, the title of an item opens it alone.

### Changed
- Questions has two tabs, Open and Closed, each with its own pages.
- A closed question says who answered it and leads to the entry with the answer. It no longer repeats the answer's text.

## [0.37.7] - 2026-12-30

### Changed
- Long lists show 10 items at a time, and the dropdown still offers 20, 50 and 100. A number that you chose before stays.
- The page where you choose what to keep from an import groups the items by area. Those without an area come last. Agents are now asked to give the area when they import.
- If an entry or a question belongs to a GitHub issue, the button beside it says Change issues, not Choose issues. An entry's window names the issue in that row.
- Below a list, arrows lead to the previous and the next page, on one line with the page number. The dropdown is at the right edge.

## [0.37.6] - 2026-12-30

### Changed
- The Work page shows one list at a time, in tabs with the number of items: Being built, Not started and Finished. Each has its own pages. The lists of the pairs and of the imported items have the same tabs.
- The README shows the issues being built and those not started in two pictures.

## [0.37.5] - 2026-12-30

### Added
- The connect command ends with the commands for the agent after an update too, not only the first time.
- It says whether `/import-memories` and `/import-questions` were run from this computer for this project, and on which day. `memoraise import` counts as `/import-questions`. A file can still be imported at any time.

### Changed
- The data version is 16. If you imported a file before this version and chose everything in it already, the command says that it was not run yet.
- The README's install steps use the new name of the zip.

## [0.37.4] - 2026-12-30

### Added
- The first line of the connect command is the server's version, with the version that this computer had.
- Every menu of the setup and the connect command has `0  Exit`, which changes nothing.

### Changed
- The connect command doesn't ask again which agents to connect in a folder where they are connected already, also if an older version connected them. It updates them and says to which version, or that all is up to date. At the end it shows the commands that connect another agent or disconnect one.
- If the version that setup brings is installed already, setup says so, and Enter no longer updates the server.
- The zip has its version in its name, and so does the folder in it: `MemorAIse-0.37.4.zip` holds `MemorAIse-0.37.4`.

## [0.37.3] - 2026-12-30

### Added
- Setup prints the installed version and the version it brings when it starts, and the installed version again at the end. It warns when it is older than what is installed, and replaces a newer version only after a yes.
- The addresses at the end of setup include the name that the router gives the server, such as `fedora.home`, if it leads to this server.

## [0.37.2] - 2026-12-30

### Added
- If Tailscale runs on the server, setup also shows its name and address there, which work on any network. When setup opens the firewall, it does so for Tailscale too. If you opened it before, run `bash ~/MemorAIse/setup.sh --lan` once more.

### Fixed
- A computer that was connected through Tailscale or another VPN was switched to the server's name at home, such as `fedora.local`, and lost the server elsewhere. Now it keeps the address it was connected with. To repair one, run the connect command there once more with the Tailscale address.
- On Fedora Workstation, whose firewall lets everybody reach this port, setup said that the firewall is closed.

## [0.37.1] - 2026-12-30

### Changed
- Every run of the setup on the server ends with all addresses of the dashboard, each with what it is for: this computer, the server's name in the local network, such as `fedora.local`, and its IP address. The name is shown only if it leads to this server. If the server accepts only this computer, setup says so, and how to change that.
- After a change of the server's address or port, setup says to run the connect command again, instead of editing the project files by hand.

### Fixed
- With a fixed IP address as `host` in `MemorAIse.toml`, the setup and the update said that the server didn't answer, although it ran.

## [0.37.0] - 2026-12-30

### Added
- `/import-memories` in every agent does what Import from an agent did with a prompt: it sends what the agent knows already, and you choose in the dashboard. Each computer does it once in a project. The server remembers when, and refuses a second time.
- `/import-questions` in every agent, and `memoraise import` in a terminal, do what Import from a file does, with a file in the project's folder, such as `open-items.md` or `TODO.md`. Without a name they show the files that look like such a list and ask. The file goes to the server as it is, and an AI neither copies nor splits it. Files outside the project's folder and hidden files are refused.
- The connect command ends with how to start: the agent to open, and the commands to try first. The last step of Set up this project shows the same.

### Changed
- The button Import from an agent goes when every connected computer has done it, no longer after the first one. Its window says which computers still have to, and gives the command instead of a long prompt. The computers in a project's Settings show when each did it. For imports made before this version, the server works out the computer from what was kept.
- Run the connect command once more on each computer to get the new commands.
- The data version is 15. The first start updates the database.

### Fixed
- 0.36.1 didn't start with Python older than 3.12: neither the connector, which needs only 3.8, nor the server, which needs 3.11.

## [0.36.1] - 2026-12-30

### Added
- GitHub is scanned by itself once a repository is connected, also for those connected before. The Decision tree shows how many possible pairs with issues wait, and so does the TO DO of `/list-memories`. New decisions and questions, such as those from an import, are compared at once, without asking GitHub again. Scan GitHub still reads everything anew.

- Computers stay connected when the server's IP address changes, for example with a new router. They find the server by its name in the local network, such as `fedora.local`, and use its last IP address if the name doesn't work. Computers that are connected already get the name by themselves the next time they reach the server, once their connector is new: run the connect command once more. Where no name works, the agent says that the address may have changed and which command to run, and that command repairs the connection without allowing the computer again.

### Changed
- The pairs with GitHub issues have a page instead of a window: short lines, one or many at a time, each choice saved at once. The Decision tree opens it at any time, without a new scan. It lists what waits, what is paired and what you left out, and every choice can be changed later.
- Every long list has pages: entries, areas, questions, work, conflicts, the decision tree and activity. A dropdown sets 20, 50 or 100 per page for all of them, and the browser remembers it.
- Common words such as "after" or "another" no longer suggest a pair.
- `/list-memories` and `memoraise list` first say what is saved, then list it, and end with a TO DO: the proposals to check, the conflicts to settle and the open questions, each with the link to its page in the dashboard. The panel in the terminal shows the TO DO too. The words come from the server, so every agent says the same. Run the connect command once more to update `/list-memories`.
- The data version is 14. The first start updates the database.

### Fixed
- Scan GitHub touched the tabs when a project had no decisions. The first line of every tab has the same gap now.

## [0.36.0] - 2026-12-30

### Added
- Choose what to keep: a page of its own for what agents proposed and what a file held, with short lines, small buttons to keep, edit or drop, and 20 lines a page. Each choice counts at once. Dropped ones can be brought back.
- Access shows the next step for a project that isn't connected yet: the command to run in its folder, with an icon to copy it.
- The Projects and Access pages say when an agent was refused because of an old project file, with the command that repairs it.

### Changed
- A new project file no longer ends the one in use. That one works until the new one is used for the first time. Removing access still ends both at once.
- "Not this one" on Access is now "I'm on another computer". It opens a window that says that nothing is deleted, and changes nothing before you choose.
- These now ask first: Done and Release on Work, every choice on Conflicts except Keep both, and Refuse on Access. A window with text you wrote closes only at the second try.
- On Access, Create a new file, Remove access, Choose projects and Remove this computer are under More.
- Import from an agent leaves out lists such as open-items.md or TODO.md, which belong to Import from a file. Its button is gone once you kept something from an agent.
- The import and scan buttons have an icon.
- GitHub is connected in the project's Settings only. The Work page links there.
- The data version is 13. The first start updates the database.

### Fixed
- The connect command checks the project file first. If the server doesn't accept it, the command gets a new one, instead of saying "connected". Its last link names the computer as the server knows it.
- An agent that starts with an old project file, or while the server is off, keeps MemorAIse! instead of failing. Its tools say what to do. In Claude Code they work again by themselves once it is repaired, without `/mcp`. Run the connect command once more in each project, so that its computer has the new connector.

## [0.35.0] - 2026-12-30

### Added
- Questions: Import from a file brings in open-items.md or another list that you kept, from a Markdown, text or CSV file or pasted. You correct and tick what is saved.
- Decision tree: Scan GitHub suggests which issues, open or closed, your decisions and open questions belong to. It also uses the branches and fixes that your computers reported. You confirm the pairs. The tree shows the issues of each decision.
- Entries: Import from an agent gives you a prompt for the agent on your computer. The agent sends what it already knows with the new tool `propose`, and it waits until you choose what to keep.
- Nothing that is imported replaces a current entry. What differs goes to the Conflicts page.

### Upgrade
- The data version is 12. The first start updates the database. On connected computers, run the connect command once more. Otherwise agents ask for permission before they use `propose`. Vibe sees the new tool after up to 24 hours, because it keeps its list of tools for that long.

## [0.34.0] - 2026-12-30

### Added
- Connecting a project to GitHub has two steps: the token, then the repository from the list that GitHub gives for it. The project and the repository don't need the same name. A token that is already saved for another project can be used again. The window says which kind of token to make, and with which permissions.
- A project shows its GitHub repository below its name if the two names differ.
- The Projects page shows how far the download of the EmbeddingGemma model is, and why it stopped if it did. Setup shows the percentage too.
- A Test button in the window that sets up a project says whether the computer is connected. The connect command now ends with a test of the project file against the server.
- Every command, file and password in the dashboard has an icon that copies it, also when the dashboard is opened over http.

### Changed
- With the dashboard open as localhost, the connect command holds the server's network address, so it works on other computers. The note beside a downloaded project file is shorter and leads to that command. If other computers can't reach the server, both say so.
- The EmbeddingGemma model is downloaded in the background, without output. Setup doesn't wait for it, and search switches to it by itself. A download that stops goes on from where it was.
- Setup and update.sh ask about the restart at the end, when everything is ready. Until then the old version keeps running, with its own files and libraries.

### Upgrade
- The data version is 11. The first start updates the database. On computers that are connected already, run the connect command once more, so that the dashboard knows their agents.

### Fixed
- After the connect command, the dashboard still said that the computer was set up but not used, until an agent ran. The command now tells the server which agents it connected or disconnected, and every page that shows a computer says that it is connected. Open pages show it by themselves. A new project's page shows its computers, and what to do next.

## [0.33.0] - 2026-12-30

### Added
- Setup asks which model search by meaning uses: the built-in one, EmbeddingGemma in llama.cpp, or an embedding server that already runs. For EmbeddingGemma it checks whether llama.cpp is installed, installs it if not, downloads the model, and starts it with the computer. An embedding server that already runs is saved only if it really answers with embeddings.
- MemorAIse! has a licence, the Apache License 2.0. The NOTICE file holds the credit that has to stay in every copy that is passed on.
- `--search` (`-Search` on Windows) answers that question beforehand.
- The Settings and Work pages of a project show each computer as a card, with the agents that saved something from it and when it was last used or last reported.

### Changed
- A new server has no embedding server in its settings until you choose one, so the dashboard no longer says that one isn't answering. An update asks about it if the address was never chosen and nothing answers there.
- Setup and update.sh ask before they restart a running server.
- The README shows the GitHub issues with their questions and decisions.

## [0.32.0] - 2026-12-30

### Added
- A project can be connected to its GitHub repository, with a token that can only read issues, or without one if the repository is public. It is optional. The Work page then shows every open issue once: those being built, with who builds them, and those that nobody has started.
- Questions and decisions can belong to GitHub issues, and the Work page shows them below the issue. Agents name it, or it is the issue they claimed. You can change it with Choose issues.
- `save` has `issues`, and an agent can write `Open question [topic] #12: ...`.

### Changed
- The data version is 10. The first start updates the database. On connected computers, run the connect command again, so that questions are linked to issues.

## [0.31.2] - 2026-12-30

### Changed
- When the embedding server doesn't answer, the Projects page says so in a notice that stands out. The admin also sees which address was tried, and what to do.
- Brief is the first tab of a project, and a project opens on it. Entries comes next.

## [0.31.1] - 2026-12-30

### Added
- setup.sh also gets new versions. Run the installed one, ~/MemorAIse/setup.sh, and choose Get the newest version. It uses update.sh, which still works on its own.

### Changed
- The README says that one script installs and updates.

## [0.31.0] - 2026-12-30

### Added
- A Decision tree page in each project: every current decision by area, with the versions it replaced below it.

### Changed
- When several agents want to change the same decision, the Conflicts page shows one card with the current decision and all their versions. One choice settles them all. Before, each version had its own card. If several agents wanted the same, all their names are there.
- Texts run to the full width of the page, on every page.
- On a phone, the open tab of a project is always in sight.
- comparison.md starts with what to use MemorAIse! for. It then shows what the eleven tools have in common, point by point in one table, and where they differ in a second one.
- The README's "Why you'll want it" says what you gain from each feature, not only what it does.
- The README shows the decision tree, the open questions and the work in progress.

## [0.30.0] - 2026-12-30

### Added
- A folder with subfolders can be one project with several parts. A checkbox in the window that allows a computer gives each subfolder its own area, and warns when the subfolders are separate projects. On a computer that is allowed already, the connect command asks the same.
- The Projects page puts projects whose names share their first part, such as clients/acme and clients/bakery, under one heading.
- comparison.md compares MemorAIse! with other memory tools, and says when one of those suits you better. The README links to it.

### Changed
- The server builds the dashboard with htpy, and every repeated part, such as a button, a window or a dropdown, is written once. The dashboard looks and works as before. This also prepares the move to Rust. The files are in the new folder `dashboard`; `dashboard.html` is gone.
- The two steps for allowing a computer stand one below the other.
- The README starts with what MemorAIse! is for and what sets it apart. The installation steps are the same.

### Upgrading
- Two libraries are new, htpy and tzdata. Setup and update.sh install them.

## [0.29.3] - 2026-12-30

### Changed
- All dropdowns have the same style. In Safari and Firefox, some of the open lists may still be the system's own.
- When you add or replace an entry, short texts say what its kind and its area are.
- Windows have short titles, such as Retire this decision?, and the name stands below. A long name no longer fills the title.

## [0.29.2] - 2026-12-30

### Changed
- The project brief has its own tab, Brief. It was at the top of the entries.

## [0.29.1] - 2026-12-30

### Changed
- The last setup step and the docs say that any agent may ask for approval the first time, not only Claude Code.

## [0.29.0] - 2026-12-30

### Added
- A computer can be allowed without a project. The command there then says so and ends, and changes nothing in the folder.

### Changed
- The window that allows a computer has two steps: check the code and the computer, then choose whether to pair its folder with a project, and which one. Nothing is saved before the last step.

## [0.28.2] - 2026-12-30

### Changed
- On the Access page, this computer no longer has a Projects button, because its projects are listed right below it. Remove access beside a project cuts off that one project, after you confirm.
- For other computers, the button is now called Choose projects. It also shows when the computer has no project yet.
- A breadcrumb, such as Projects › web-crawler › Questions, replaces the All projects link at the top of each page.
- When the connect command finds an older project file for the same project in the folder, the newly downloaded one replaces it. The first setup step no longer tells you to delete it. Files for different projects or servers are still left alone.
- The last setup step has no Back button.

## [0.28.1] - 2026-12-30

### Changed
- The window that allows a computer shows the code in a panel of its own, with what to compare, and has more space between its questions.
- The window for a new project says what a slash in the name does. It only keeps names that start the same together in the list.

## [0.28.0] - 2026-12-30

### Added
- The project brief is formatted: headings, bold, italic, lists, links, quotes and code. You write it in an editor with buttons, without typing Markdown, and it counts the characters. Pasted Markdown and pasted formatted text keep their formatting. It is stored as Markdown, which the agents get. Briefs that you have stay as they are until you change them.

### Changed
- An opened entry no longer highlights **Replace**. **Replace** and **Retire** are apart, each with a line on what it does.
- Buttons that take something away are red, also the one that confirms: Retire, Remove, Drop, Delete, Create new file, and Discard on the Conflicts page.
- All windows are narrower, and shorter where they were long. The setup window shows the file's text and the list of changes only when you ask. On small screens the buttons stay in sight while the window scrolls.

### Fixed
- The setup window didn't fit small laptops and phones, and its list of agents was hard to tap on a small phone.
- On phones of 320 pixels wide the menu was wider than the screen.

## [0.27.0] - 2026-12-29

### Added
- A logo: the brain of Font Awesome on a yellow tile, and the name with **AI** in yellow. It is at the top of every page, in the browser's tab, and as `docs/images/logo.svg`.
- Font Awesome icons in the menu, the tabs, the project cards and the entries. Decisions, notes and mistakes each have their own.
- **Connect a computer** on the Projects page. While a computer waits to be allowed, this moves to the top of the page and leads to Access.
- `docs/credits.md` with the licences of the icons and the font.

### Changed
- New look for the whole dashboard, in light and dark: the font Schibsted Grotesk, new colours, and projects as cards.
- The sign-in page shows connecting a new computer beside signing in, with its three steps. The window with the command has numbered steps joined by a line.
- On a phone the menu shows only icons, on one line. Screen readers still read their names.
- The icons and the font are inside `dashboard.html`, so the dashboard still needs no internet. The page's security policy now allows fonts from the page itself.
- New pictures in the documentation, now also with the Questions and Work tabs.

## [0.26.0] - 2026-12-29

### Added
- Connecting a computer needs no download and no sign-in on it. Run one command in the project's folder, and it shows a short code. The dashboard shows which computer asks, with the same code. Choose which computer it is and its project, and press **Allow**. The command then writes the project file and connects the agents.
- **Connect this computer** on the sign-in page, and **Connect a computer** on the Access page, show that command. They work without a login and show nothing about your projects.
- A computer that was allowed gets a key of its own, which only fetches files for the projects it may use. In the folder of another allowed project, the command asks only which project it is. A second copy of a project shares the same token.
- People other than the admin type the code to see their own computer's request.
- Requests expire after 10 minutes, or 30 seconds after the command stopped. At most 20 can wait at once, and 5 from one address.

### Changed
- `setup.sh` and `setup.ps1` that come from a running server know its address. Without options they connect to it, and they never install a second server.
- In the setup's menu, connecting a project's folder no longer needs a project file. It asks for the server's address.
- The data version is 9. The update converts older data by itself, after setup's backup. Project files that you have keep working.

### Fixed
- The name typed under **This computer** was only in that browser, until the first download. After opening the dashboard at another address it seemed erased. It is now saved on the server at once, and the page offers the computers that the server knows.
- The connect command works when it was copied with invisible characters, such as no-break spaces.

## [0.25.0] - 2026-12-29

### Changed
- A project file downloads with the project and the computer in its name, such as `MemorAIse.project.web-crawler.home-laptop.toml`, so several downloads no longer clash. The connect command renames it to `MemorAIse.project.toml`, the name that the agents look for. Files that you already use keep working.
- The connect command stops, without choosing or overwriting, if the folder has more than one project file. To replace a file, delete the old one first.
- The computer's name is also at the top of the project file.
- Project files with the longer name are kept out of git too, and refused if they were committed.

## [0.24.0] - 2026-12-29

### Changed
- The database and its backups are in `~/.local/share/MemorAIse`, and `MemorAIse.toml` is in `~/.config/MemorAIse`, apart from the program in `~/MemorAIse`. On Windows they are in `%LOCALAPPDATA%\MemorAIse` and `%APPDATA%\MemorAIse`. `XDG_DATA_HOME` and `XDG_CONFIG_HOME` are followed.
- Setup moves what you have when it updates: with the server stopped, after a backup, and it checks the copy before it deletes the old files. An interruption loses nothing. Paths that you set by hand keep pointing to the same places, and a database that is already in the new place is never replaced.
- A relative folder for backups or for Lance now starts from the database's folder.

### Added
- `setup.sh` shows where the database is, and can move it with its backups to another folder.

### Fixed
- Setup backs up the data before an update also when the database is in a folder that you chose.

## [0.23.0] - 2026-12-29

### Added
- `setup.sh` prints the settings in place when it is started without options: who can reach the server and at which address, the port, whether it starts with the computer, the firewall, and the automatic backups. **Change the settings** changes any of them and restarts the server, without installing anything. If the server doesn't start with the new settings, the earlier ones come back. A first install shows the same list before it begins.
- When the port changes, the firewall rule that setup added follows, after asking. When only this computer may reach the server, the rule is removed.

### Changed
- When only this computer can reach the server, setup says so at the end, and how to open it to the local network. When the firewall is closed, it says that too.

### Fixed
- The address that setup prints could be one of a VPN or of Docker, which other computers can't reach. It now prints the address on the local network, lists others if there are several, and checks that the server answers there. The firewall rule is for that network too.

## [0.22.0] - 2026-12-29

### Added
- Open questions: when an agent ends its turn with a question that a decision of the project depends on, the question is kept until somebody answers it. New sessions on every computer start with the list, so that no agent guesses.
- Two tools for agents: `questions` lists them, and `answer` passes on your answer from any computer. There is no tool to create one. The hook that runs after each turn takes them from the agent's answer, where the agent marks them. If the answer ends with a question without the mark, the agent is asked once whether it matters, at most every ten minutes in a session.
- An answer becomes the current decision on the question's topic. If it differs from the current decision, or from what was answered on another computer, nothing is overwritten and both are on the Conflicts page.
- A Questions page in each project, to answer a question or drop it with a reason, and to see the closed ones.

### Changed
- The data version is 8. The update converts older data by itself, after setup's backup. Run the connect command again in your projects, on every computer. Without it, that computer's questions aren't kept. Vibe may take up to 24 hours to see the new tools.

## [0.21.0] - 2026-12-29

### Added
- `update.sh`, for Linux and macOS: gets the new version from the git repository, stops the service, backs up the data, replaces the files and starts the service again. If the new version doesn't start, or the update is interrupted, the old version and its data come back. It changes nothing if you already have the newest version, or if the repository's is older.
- `[update] repository` in `MemorAIse.toml`, the address of that repository. `update.sh` asks for it once if it is empty.

## [0.20.1] - 2026-12-29

### Added
- Setup asks what to do when it is started without options: install or update the server, connect the agents in a project's folder, or remove the server. For the server it asks who should reach it, only this computer or the local network. With options it works as before.
- If the server's files are not beside the setup script, it asks for the folder where you unzipped them.

### Changed
- The README, the installation page and the setup scripts explain how to install from `MemorAIse.zip`, because the project isn't on GitHub yet. The GitHub commands are marked as working only after publishing, and where nobody can answer, running setup without its files says to use the zip.

### Fixed
- Setup showed no admin password if the zip was unzipped in the home folder, because that folder is also where MemorAIse! is installed. If that happened to you, run `~/MemorAIse/memoraise admin-password`.

## [0.20.0] - 2026-12-29

### Added
- Claims: before an agent builds a feature or a fix, it claims the work on the server, by issue number or title. Each piece of work has one claim. The second computer is told who has it, and asks you before it goes on. A claim ends when it is released, when its branch or fix is merged, or after 3 days without activity (`[work] claim_days` in `MemorAIse.toml`).
- Each computer reports its branches, worktrees and the issue numbers in them when a session starts and after every turn, also what it hasn't pushed. It sends names, numbers and commit titles, never code. A claim is also refused when another computer has unmerged work on the issue, or a merged commit says that it fixes it. No GitHub token is needed.
- A Work page in each project: who is building what, issues that are on more than one computer, what is finished, and when each computer last reported.
- Open sessions hear at the next message when someone else claims work. New sessions start with the list.
- Two tools for agents, `claim` and `release`, and `work` in the answer of `get_context`.

### Changed
- The data version is 7. The update converts older data by itself, after setup's backup. Run the connect command again in your projects, on every computer, so that branches are reported and the new tools run without asking. Vibe may take up to 24 hours to see new tools.
- `MEMORAISE_TEST_PORT` lets parts of the tests run side by side.

## [0.19.0] - 2026-12-28

### Added
- For testing, `[lance]` in `MemorAIse.toml` keeps a second copy of all entries in Lance. The Entries page can then show the same search in both databases side by side, with times. It is off by default, and LanceDB is installed only when it is on.
- An Areas page in each project, to move one or more entries to another area.

### Changed
- When you add an entry, the topic and the area are dropdowns with a search field and "Create new". An existing topic shows its current entry first, and says whether yours replaces it or is added to the note.

## [0.18.0] - 2026-12-28

### Added
- Possible overlaps: after a decision is saved, it is compared with the other current ones. If the nearest is close enough, the pair appears on the Conflicts page, where you keep both or only one. Saving doesn't wait for it. Existing decisions are compared once after the update. It finds about half of the overlaps in our examples, with some false alarms, and needs EmbeddingGemma or the built-in model.
- Documentation in the `docs` folder, with pictures of every dashboard page.

### Changed
- The README is short and points to the documentation.
- The data version is 6. The update converts older data by itself, after setup's backup.

## [0.17.0] - 2026-12-28

### Added
- Every entry keeps the AI model and the agent's version, or "unknown". An entry's details show them, and Activity can show only some agents or models.
- A Backups page for the admin: times, weekdays, days to keep and folder, the last and next backup, the backups that exist, and a button to back up now. It changes only those values in `MemorAIse.toml`, without a restart.
- Activity shows a graph with one square per day over the last 12 months. Choosing a day lists what was saved, replaced or retired then. It starts with decisions; notes and mistakes can be added.
- Every entry has a stored status: current, replaced or retired. The database sets it. Entries from before get theirs in the update.

### Changed
- Retiring needs a reason everywhere: for agents, in the dashboard, with `/remove-memory`, and with `memoraise remove ID --why TEXT`.
- The data version is 5. The update converts older data by itself, after setup's backup. Run the connect command again in your projects, so that the model is recorded.

## [0.16.0] - 2026-12-28

### Added
- Open sessions no longer miss changes. At each message, a hook asks the server what others changed since the session last looked, and gives the agent only that. Nothing is added if nothing changed, and a slow or absent server doesn't hold up the message.
- Automatic backups, every night at 3:00, kept for 7 days. `[backup]` in `MemorAIse.toml` sets the times, the weekdays, how many days copies are kept, and the folder. A backup that was missed is made at the next start, and the dashboard tells the admin when one fails. Settings files without this section use these defaults.
- Setup asks whether to start MemorAIse! with the computer, or takes `--autostart yes|no` (`-AutoStart`).
- With `--lan`, setup offers to open the port in Windows Firewall, `ufw`, `firewalld` or the macOS firewall, or takes `--firewall yes|no` (`-Firewall`). Except on macOS, only the local network gets in. Uninstalling removes the rule.
- The connect command says when the server can't be reached, and what to check.

### Changed
- Agent files now also answer to `"message"` in `say`. Run the connect command again in your projects to add the new hook.

## [0.15.0] - 2026-12-28

### Added
- The connect command lets the agents you choose read, search and save memories without asking. Retiring an entry still asks.
- A project brief, written in the dashboard: what the project is, its goal and where it stands. Every agent gets it first, before the decisions, and can't change it.
- Agents are plugins: one file for each in the server's `agents` folder. A new file there is enough for the dashboard, the connect command and the hooks to know the agent.

### Changed
- `connect.py` holds only what all agents share. The connect command fetches the agents' files from the server.

## [0.14.0] - 2026-12-28

### Added
- Mistakes, a third kind of entry next to decisions and notes: what went wrong, how it shows, and what to do instead. Agents get them when a session starts and save new ones themselves. The dashboard, `/add-memory` and `memoraise add --mistake` can add them too.
- `search` and the dashboard's entries can be limited to one kind.

### Changed
- The connect command approves the MemorAIse server in the project's `.mcp.json` for the agents you name, so Claude Code and Qwen Code no longer ask. It approves nothing else, and only in that project.
- `connect.py remove`, run in a project, also makes the agent stop using the server there.

## [0.13.0] - 2026-12-28

### Changed
- Claude Code and Qwen Code are connected only by the project's `.mcp.json`, which setup writes. It no longer registers them for all projects, and removes the earlier registration. Vibe can't read that file, so it keeps its own.
- The connect command runs in the project's folder, after the project file is saved there. After this update, run it once in each project you already have.
- The dashboard's setup has three steps instead of four, and lists what the command changes.

## [0.12.1] - 2026-12-28

### Changed
- The dashboard's setup step chooses agents in a multi-select dropdown, like the one for computers.

### Fixed
- The Copy button in that step appears as soon as an agent is chosen, not only after coming back to the step.
- Escape in an open dropdown closes the dropdown, not the window around it.

## [0.12.0] - 2026-12-28

### Added
- Commands inside the agents: `/add-memory`, `/remove-memory` and `/list-memories`. Only you can start them, never the AI by itself.
- `memoraise` in a terminal: a panel to browse, filter, read, add, replace and remove memories without an AI, and the single commands `list`, `add` and `remove`.
- `get_context` accepts `all_notes`, which lists the pull request summaries with the other notes.
- `connect.py remove AGENTS` disconnects agents again.

### Changed
- Setup no longer connects every agent it finds. It asks which ones, or takes their names, and leaves the others alone. The dashboard asks the same, and remembers your choice.
- What is specific to an agent is one entry in `connect.py`, which setup on every system and the dashboard use. `connect.py setup` and `connect.py remove` replace `connect.py hooks`.

### Fixed
- After Vibe was opened in a folder without a project, it had no MemorAIse! tools in any project for up to a day, because it remembered the empty list.

## [0.11.1] - 2026-12-28

### Added
- The setup steps in the dashboard, and the README, show how to add MemorAIse! to a project's own `.mcp.json`, and how to accept it in Claude Code and Qwen Code.

## [0.11.0] - 2026-12-28

### Added
- The server offers `setup.sh` and `setup.ps1`, so one command connects a computer's agents without anything from GitHub.
- `setup.sh connect URL qwen` and `setup.ps1 -Connect URL -Agent qwen` connect only one agent.

### Changed
- After you download a project file, the dashboard leads through three numbered steps: save the file, connect the agents, start working. The command for the second step is filled in, also for Windows.

## [0.10.1] - 2026-12-28

### Added
- Each change in Activity shows an excerpt on a second line: the start of the entry, only the new part of an extended note, or why an entry was retired.

## [0.10.0] - 2026-12-28

### Added
- Areas: an entry can belong to a part of the project, such as `frontend`. `get_context` and `search` can be limited to one area, and always include entries without an area. `save` and `append` accept an area, and the Entries page groups and filters by it.
- A search bar on the Access page narrows computers and projects while you type.
- Activity can be filtered by one or more computers.
- A panel for connecting AI agents from the dashboard, marked as upcoming. It doesn't do anything yet.

### Changed
- The connect commands are shown for one agent at a time.
- Windows in the dashboard close with an × at the top right.
- The database is updated to data version 4 at the first start. Earlier versions of MemorAIse! can't open it afterwards; setup makes a backup first.

## [0.9.2] - 2026-12-28

### Changed
- On the Access page, other computers are chosen from a dropdown where you can tick several, instead of all being listed.

## [0.9.1] - 2026-12-28

### Changed
- The Access page no longer asks which computer a project file is for. It recognises the computer you are on, lists every project you may use, and downloads a file in one click. Other computers are managed in a separate list.
- The connect command prints an address that tells the page the computer's name.

## [0.9.0] - 2026-12-28

### Added
- Agents get the project's current decisions when a session starts, without having to ask for them.
- When files changed and nothing was saved, agents are asked once to save what was decided.
- Merged pull requests without a summary are given to the next agent to sum up, as the note `pr-<number>`.
- `connect.py hooks` sets this up for Claude Code, Qwen Code and Vibe, and `connect.py hooks remove` undoes it. The setup scripts run it.

### Changed
- `get_context` lists pull request summaries by number only.

## [0.8.1] - 2026-12-28

### Changed
- Activity shows one line per change, with a link that opens the entry.
- The Entries page says what an entry is.

## [0.8.0] - 2026-12-28

### Changed
- A new Access page lists the computers. You name a computer once, tick the projects it may use, and download each project's file there. Project files are no longer created anywhere else.
- A project's Access tab is now Settings, for the admin.
- Existing computers, project files and data from 0.5 to 0.7 are kept. Older versions can't open the data afterwards.

## [0.7.1] - 2026-12-28

### Changed
- "New project" asks only for a name. "Create project file" is a step of its own: it picks from the existing projects, says what the file is for, and suggests the computers you already use.

## [0.7.0] - 2026-12-28

### Added
- Each person can have their own username and password for the dashboard. The admin adds people and chooses which projects each one sees and changes.
- Computers belong to the person who created their project file. They stop working when that person is removed or loses the project.

### Changed
- You sign in as `admin`. After an update, the password is your earlier dashboard key.
- The command `dashboard-key` is now `admin-password`.
- Entries saved in the dashboard carry the name of the person, such as `anna (dashboard)`.
- Data from 0.5 and 0.6 is brought up to date at the first start. Older versions can't open it afterwards.

## [0.6.2] - 2026-12-28

### Changed
- The sign-in page says where the dashboard key comes from, and that it is not a project's token.

## [0.6.1] - 2026-12-28

### Changed
- The dashboard and the README say what a memory is: a project's own store of decisions and notes.

## [0.6.0] - 2026-12-28

### Added
- One form creates a project file. The project and the computer are picked from lists, or entered as new.
- A lost project file can be replaced in one step. The old one stops working.
- The project list shows each project's changes per week over 12 weeks.

### Changed
- The name is written MemorAIse! wherever people read it. Files, commands and the MCP server keep MemorAIse.
- One name everywhere: what was called a memory or memory path is now the project, in the dashboard, the project file (`project = "..."`), the dashboard's API and `get_context`. Project files and databases from 0.5.0 still work.

## [0.5.0] - 2026-12-28

### Added
- `setup.sh` for Linux and macOS and `setup.ps1` for Windows: install, update, connect the agents, uninstall.
- Built-in multilingual search model for when the embedding server is off or down. Each entry keeps a vector per model.
- `read` tool: one topic in full.
- `append` tool: adds to a topic's note without replacing anything. Simultaneous appends are all kept, and a decision is refused.
- `restore` command, which checks the backup and first saves the current data.
- `get-model` command, and `built_in_model` and `built_in_url` settings.
- `server.py.lock` fixes the version of every library.
- This changelog.

### Changed
- **Breaking:** a database from 0.4.0 or earlier is refused.
- With vectors on, words only lift entries that contain all of them. Common words used to push good matches down.
- Missing vectors are added while the server runs, not only at its start.

### Fixed
- An entry too long for the embedding server lost its vector and blocked the ones after it.
- A dead embedding server could slow down every save and search.
- The connector could garble accented text on Windows.

## [0.4.0] - 2026-12-28

### Added
- Separate memories: each has its own path, table, search index and tokens, and can be deleted alone.
- `MemorAIse.project.toml`, one file per project folder with the server address, memory path and token.
- `connect.py`, registered once per agent, which reads the project file. It keeps that file out of git and refuses a committed one.
- Dashboard to create memories and tokens, browse, search, edit and retire entries, see history and activity, settle conflicts and delete a memory.
- Rejected saves are kept until someone settles them.
- `dashboard-key` command.

### Changed
- **Breaking:** a database from an earlier version is refused.
- **Breaking:** agents connect through `connect.py` or `/mcp/<memory path>`; plain `/mcp` is gone.
- **Breaking:** the agent tools no longer take a `project`, because the token decides the memory.
- The author of an entry is the computer's name plus the agent's name.

### Removed
- `add-client`, `remove-client` and `clients` commands. The dashboard replaces them.

## [0.3.0] - 2026-12-28

### Added
- `port` accepts a range, such as `"7400-7410"`, and uses the first free port. A fixed port still works.
- The server prints its address and port when it starts, and says so if the port is taken.

## [0.2.0] - 2026-12-28

### Added
- `MemorAIse.toml` holds every setting. A missing or misspelled one stops the start and is named.

### Changed
- The project is called MemorAIse.
- Vectors are compared inside SQLite by `sqlite-vec`, not in Python.

### Removed
- Environment variables for settings, and the numpy dependency.

## [0.1.0] - 2026-12-28

### Added
- First version: an MCP server on one SQLite file, with keyword search, optional vectors and a token per client.
- One current entry per topic. A change must name the entry it replaces, and a stale one is returned as a conflict.
- History of every topic, and a `backup` command.
