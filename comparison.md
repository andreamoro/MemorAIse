# How MemorAIse! compares

**MemorAIse! is the place where you decide, and all your agents follow.** Most tools here keep what happened. MemorAIse! keeps what you decided.

## Use MemorAIse! for

- **Coding agents on more than one computer** that must follow the same decisions.
- **Agents of different makers in one project.** Claude Code, Qwen Code and Mistral Vibe share one memory.
- **Decisions that change.** An agent with yesterday's context is refused when it tries to save over what you decided today.
- **Work that must not be done twice.** An agent claims an issue before it builds it.
- **Work that has an order.** Decisions can wait for others, and an issue on hold is refused to every agent until you lift the hold.
- **Keeping it at home.** It runs on your own network, without a cloud account.

If you want a record of everything that was said, notes to write in yourself, or memory for a product that you build, [another tool fits better](#when-another-tool-fits-better).

## What these tools have in common

All twelve tools here keep context after a session ends. Eleven give it to agents over MCP, and Agent Memory does it as a plugin of Paseo. For Supermemory and Mem0, I found an MCP server only in the hosted version.

Most also run on your own computer and offer project separation, semantic search and version history. Several also tidy up their texts. That is the entry ticket, and MemorAIse! has it too. What sets it apart is [who has the last word](#where-they-part).

✅ yes · 🟡 partly, or with a condition · ❌ no · **?** not found in its own pages

| | Shared by your computers, without a cloud | Semantic search | Project separation | Automatic loading | Automatic saving | Dashboard | Version history | Works without an LLM |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| **MemorAIse!** | ✅ | ✅ | ✅ | ✅ | 🟡 ¹ | ✅ | ✅ | ✅ |
| [ai-memory](https://github.com/akitaonrails/ai-memory) | ✅ | 🟡 optional | ✅ | ✅ | ✅ | 🟡 read-only wiki | ✅ | ✅ |
| [mcp-memory-service](https://github.com/doobidoo/mcp-memory-service) | ✅ | ✅ | 🟡 by tags | ✅ | ✅ | ✅ | 🟡 superseded ones | ✅ |
| [Basic Memory](https://github.com/basicmachines-co/basic-memory) | 🟡 if you sync the files | ✅ | ✅ | 🟡 Claude Code | 🟡 if turned on | 🟡 cloud | 🟡 cloud | ? |
| [funes](https://github.com/huggingface/funes) | 🟡 through Hugging Face | ✅ | ? | 🟡 when the agent asks | ✅ | ? | ✅ | ✅ |
| [Official MCP memory server](https://github.com/modelcontextprotocol/servers/tree/main/src/memory) | 🟡 no sign-in | ? | 🟡 one file each | ? | ? | ? | ❌ | ✅ |
| [Cognee](https://github.com/topoteretes/cognee) | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ? | 🟡 fewer functions |
| [Graphiti](https://github.com/getzep/graphiti) | 🟡 no sign-in | ✅ | 🟡 by group | ? | ? | ? | ✅ | ❌ |
| [Supermemory](https://github.com/supermemoryai/supermemory) | 🟡 without MCP | ✅ | ✅ | ✅ | ✅ | 🟡 hosted | ✅ | ❌ |
| [Mem0](https://github.com/mem0ai/mem0) | 🟡 without MCP | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| [AI Context Flow](https://plurality.network/ai-context-flow/for-developers/) | ? hosted | ? | ✅ | ✅ | 🟡 the agent does | ✅ | ✅ | ? |
| [Agent Memory for Paseo](https://github.com/wlecki/paseo-project-memory) | 🟡 agents on one Paseo machine | ❌ by words | ✅ | ✅ | 🟡 the agent does | ✅ | 🟡 undo, and superseded ones | ✅ |

¹ Agents save decisions, notes and mistakes, and are reminded to. MemorAIse! doesn't record whole sessions.

**Merging and rewriting texts** isn't special either. ai-memory does it by itself once you turn it on, mcp-memory-service sums up similar memories, Basic Memory has a skill for your agent, and Cognee merges duplicates when called. MemorAIse! only suggests, and you accept, with an optional text model on your own server. It writes one text for topics that say the same, and suggests a clearer one for long texts. For a single text, a result that changes a number, a name or a word such as "not" is dropped, so in my tests only about 1 in 4 long texts got a suggestion. For merged topics, lost numbers and names are listed, but a draft can still be wrong, so compare it with the old texts. The old text stays in the history.

## Where they part

The difference is in who has the last word when agents don't agree, need an answer, or are about to build the same thing:

| | One current decision per topic | Refuses a save from outdated context | You settle the conflict | One list of questions for you | Claims work before it is built |
|---|:-:|:-:|:-:|:-:|:-:|
| **MemorAIse!** | ✅ | ✅ always | ✅ | ✅ | ✅ |
| ai-memory | 🟡 one page, can be replaced unchecked | 🟡 if the agent asks for the check | ? | 🟡 as messages, or in handoffs | 🟡 handoffs and managed work |
| mcp-memory-service | 🟡 guesses which is outdated | ? | ? | ? | ? |
| Basic Memory | ? | 🟡 guards notes against overwriting | ? | ? | ? |
| funes | ❌ keeps what was said | ❌ | ? | ? | ? |
| Official MCP memory server | ? | ? | ? | ? | ? |
| Cognee | ? | ? | ? | ? | ? |
| Graphiti | 🟡 an LLM decides | ? | ? | ? | ? |
| Supermemory | 🟡 the newer fact wins | ? | ? | ? | ? |
| Mem0 | ❌ adds, never replaces | ? | ? | ? | ? |
| AI Context Flow | ? | ? | 🟡 you can go back a version | ? | ? |
| Agent Memory for Paseo | 🟡 if the agent says what it replaces | 🟡 if it names a replaced one | 🟡 you can undo a save | ? | ? |

**An example.** This morning, the agent on your laptop moved the project to DuckDB. Tonight, a session still open on your desktop tries to save "tune FalkorDB". A memory that only adds now holds both, and the next agent gets whichever its search ranks higher. MemorAIse! refuses the second save, gives that agent the newer decision, and shows you the versions side by side. If more agents disagree, they are all on the same card, and you choose once.

![Four versions of a decision on one card, waiting for you to choose](docs/images/conflicts.png)

## Next to ai-memory, the closest one

ai-memory records your sessions by itself, supports more than 20 agents and does much that MemorAIse! doesn't. The two answer different questions: what happened, and what holds now.

| | ai-memory | MemorAIse! |
|---|---|---|
| **An agent saves from old context** | The page is replaced, unless the agent asks for a check. The old version stays in the history | Refused every time. The agent gets the newer decision |
| **Agents disagree** | Likely contradictions are flagged. I found no place where you pick the one that counts. You can have its own automatic changes wait for your approval | All versions are on one card, and you pick one |
| **An agent needs your answer** | It can send a message to an inbox that you read, and its documentation suggests a format for such questions. The answer goes back as a message | One list for each project. Your answer becomes the current decision, and all three agents can hear it while they work |
| **Two agents want the same work** | One session at a time holds a line of work, called a workstream. A second one gets its own | An issue that is claimed or on hold is refused to the others |
| **What to build next** | Next steps are passed on in handoffs. I found no build order and no GitHub issues | [The decision tree](docs/dashboard.md#decision-tree) shows what is ready, and what waits for what. GitHub issues are beside the decisions they belong to |

## When another tool fits better

| You want | Look at |
|---|---|
| A record of whole sessions, handoffs between agents, or one of its 20 and more agents | **ai-memory**, the closest to MemorAIse! |
| To search the original words of past sessions | **funes**. It answers "what did we say?", and MemorAIse! "what holds now?" |
| Memory for agents built with LangGraph, CrewAI or AutoGen | **mcp-memory-service** |
| Notes that you write too, as Markdown files, in Obsidian for example | **Basic Memory** |
| A small graph of facts on one computer | **The official MCP memory server** |
| Questions that follow relations between many facts, or what was true at a certain date | **Cognee**, **Graphiti** |
| Memory without running a server, or inside your own product | **Supermemory**, **Mem0** |
| One memory for chat apps and coding agents, hosted for you | **AI Context Flow** |
| A memory inside [Paseo](https://paseo.sh), with nothing else to install | **Agent Memory for Paseo** |
| A memory inside [Orca](https://github.com/stablyai/orca), with goals and rules for each project | [**Project Brain**](https://github.com/bogusweb/orca-project-brain) |
| An issue tracker for agents, with dependencies between tasks | [**Beads**](https://github.com/gastownhall/beads) |

**Similar at first sight, but for another job:**

- [**Regia**](https://github.com/cryptosecco/orca-regia-plugin), a plugin for Orca, is a control room and not a memory. It shows live which bots work, what waits for you, and who hands work to whom. It can send your choice to a bot, but it doesn't keep it as a decision for the others.
- [**Paseo**](https://github.com/getpaseo/paseo) and [**Orca**](https://github.com/stablyai/orca) themselves start and steer many agents at once. MemorAIse! doesn't start agents. It gives those you run the same decisions.

## What MemorAIse! doesn't do

- It can't force an agent to obey. It controls what is saved and who gets a claim, and gives every agent your decisions. An agent can still write code that ignores them, or forget to claim.
- It doesn't record your conversations. If no agent saves a decision, it isn't there. Agents are reminded to save, but they judge what counts.
- It refuses a second decision on the same topic every time. Two that contradict each other under *different* topics are only pointed out, and [my tests](docs/how-it-works.md#possible-overlaps) found about half of them.
- It doesn't show live what each agent is doing, and sends no notifications. You see its questions and claims in the dashboard.
- It doesn't check whether an agent saves a password or a token. Agent Memory for Paseo refuses the common kinds.
- It connects three agents so far, and ai-memory more than 20. [Adding one](docs/add-an-agent.md) takes a single file.
- Traffic is plain HTTP, for a network you trust. From outside, use a VPN.
- It is young. The tests run on Linux with the real server and simulated computers. Claude Code, Qwen Code and Vibe were run for real, but with a stand-in for the AI model. I haven't run the tests on macOS or Windows yet.

## Sources

Checked on 30 and 31 December 2026, from the projects' own pages where I could. A **?** means that I didn't find it there, not that the tool can't do it. I read about these tools and didn't install them, and some of the pages were copies from October to December. These tools change quickly, so if something here is wrong or out of date, please open an issue and I'll correct it.

- ai-memory: [README](https://github.com/akitaonrails/ai-memory), and [usage](https://github.com/akitaonrails/ai-memory/blob/master/docs/usage.md) for the optional check, [messages](https://github.com/akitaonrails/ai-memory/blob/master/docs/agent-messaging.md) for questions, [workstreams](https://github.com/akitaonrails/ai-memory/blob/master/docs/managed-workstreams.md), and [features](https://github.com/akitaonrails/ai-memory/blob/master/docs/features.md) for approving changes
- mcp-memory-service: [README](https://github.com/doobidoo/mcp-memory-service)
- Basic Memory: [README](https://raw.githubusercontent.com/basicmachines-co/basic-memory/main/README.md)
- funes: [README](https://github.com/huggingface/funes) and [announcement](https://huggingface.co/blog/funes)
- Official MCP memory server: [README](https://raw.githubusercontent.com/modelcontextprotocol/servers/main/src/memory/README.md)
- Cognee: [README](https://github.com/topoteretes/cognee), [MCP server](https://raw.githubusercontent.com/topoteretes/cognee/main/cognee-mcp/README.md) and [Claude Code plugin](https://docs.cognee.ai/integrations/claude-code-integration)
- Graphiti: [README](https://github.com/getzep/graphiti) and [MCP server](https://help.getzep.com/graphiti/getting-started/mcp-server)
- Supermemory: [README](https://github.com/supermemoryai/supermemory), [self-hosting](https://supermemory.ai/docs/self-hosting/configuration), [Claude Code plugin](https://supermemory.ai/docs/integrations/claude-code) and [versions](https://supermemory.ai/docs/api-reference/content-management/update-a-memory-creates-new-version.md)
- Mem0: [README](https://github.com/mem0ai/mem0), [Claude Code plugin](https://docs.mem0.ai/integrations/claude-code) and [history](https://docs.mem0.ai/api-reference/memory/history-memory). Its local MCP server, OpenMemory, was removed in July 2026, according to [this article](https://zarviz.com/blog/mem0-mcp-server-shared-memory/)
- AI Context Flow: [page for developers](https://plurality.network/ai-context-flow/for-developers/)
- Agent Memory for Paseo: [README](https://github.com/wlecki/paseo-project-memory) and [design](https://github.com/wlecki/paseo-project-memory/blob/main/DESIGN.md), version 2.1.1
- Regia: [README](https://github.com/cryptosecco/orca-regia-plugin). Project Brain: [README](https://github.com/bogusweb/orca-project-brain). Paseo: [README](https://github.com/getpaseo/paseo)
- Merging and rewriting: [ai-memory](https://raw.githubusercontent.com/akitaonrails/ai-memory/main/README.md), [mcp-memory-service](https://glama.ai/mcp/servers/@doobidoo/mcp-memory-service/blob/7b4defdacf663c170634d90b094868954a8c4af1/CONSOLIDATION_TEST_RESULTS.md), [Basic Memory](https://tessl.io/registry/skills/github/basicmachines-co/basic-memory/memory-defrag), [Cognee](https://docs.cognee.ai/guides/memify-entity-deduplication)
- Beads: [README](https://raw.githubusercontent.com/gastownhall/beads/main/README.md)
