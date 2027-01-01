# Add another agent

Each agent is one file in the `agents` folder of the server, named after the agent's command: `claude.py`, `qwen.py`, `vibe.py`. To support another one, put a file there. Nothing else has to change, and the server doesn't need a restart: the dashboard offers the agent at once, and the connect command fetches the file from the server.

```python
"""agents/example.py, for an agent that is started with the command  example."""
import connect

NAME = "Example Agent"          # as people see it
READS_MCP_JSON = True           # False if the agent has to be told about the MCP server in its own settings
FOLDER = connect.settings_folder(".example")

def add(program, project):      # the agent's program, and the project's folder
    connect.json_hooks(FOLDER / "settings.json", "example", True, working=True)
    connect.set_skills(FOLDER / "skills", True)

def remove(program, project):   # undoes add; project is None outside a project
    connect.json_hooks(FOLDER / "settings.json", "example", False)
    connect.set_skills(FOLDER / "skills", False)

# Optional: an open session of this agent takes the MCP server's tools when they change. Without it, the connect command says to restart the agent.
# RECOVERS = True
# Optional: names of environment variables in which the agent tells its session, version and model.
# SESSION, VERSION, MODEL = "EXAMPLE_SESSION", "EXAMPLE_VERSION", "EXAMPLE_MODEL"

def say(what, text):            # what the agent expects from its hooks: what is "start", "message", "work" (after a tool) or "stop"
    return {"text": text}
```

The three files that come with MemorAIse! are the best examples. `connect.py` has what they share: `edit_json` and `edit_text` change a settings file and leave the rest of it alone, `json_hooks` and `set_skills` add the hooks and commands (leave out `working=True` if the agent can't hear anything after a tool), `run` runs the agent's own program, and `WITHOUT_ASKING` lists the tools to allow. A file that doesn't work is left out with a message, and the others keep working. An update of the server keeps the files you added.

These files are programs that run on every computer that connects, just like `connect.py`. They come only from the server's own folder, never from a project, so add only files you trust.
