"""Qwen Code reads the project's .mcp.json, and keeps its own list of the servers that were approved there."""
import connect

NAME = "Qwen Code"
READS_MCP_JSON = True
# What it tells its hooks and MCP servers. As an MCP client it calls itself version 0.0.1.
SESSION, VERSION, MODEL = "QWEN_CODE_SESSION_ID", "QWEN_CODE_STARTUP_VERSION", "QWEN_CODE_MODEL"
FOLDER = connect.settings_folder(".qwen")


def add(program, project):
    connect.run(program, "mcp", "remove", "--scope", "user", "MemorAIse")       # from before 0.13; fails if there is none
    connect.run(program, "mcp", "approve", "MemorAIse", folder=project, must=True)
    connect.edit_json(FOLDER / "settings.json", lambda data: allow(data, True))
    connect.json_hooks(FOLDER / "settings.json", "qwen", True, working=True)
    connect.set_skills(FOLDER / "skills", True)


def remove(program, project):
    connect.run(program, "mcp", "remove", "--scope", "user", "MemorAIse")
    if project:
        connect.run(program, "mcp", "reject", "MemorAIse", folder=project)
    connect.edit_json(FOLDER / "settings.json", lambda data: allow(data, False))
    connect.json_hooks(FOLDER / "settings.json", "qwen", False)
    connect.set_skills(FOLDER / "skills", False)


def allow(data, yes):
    connect.keep_in(data.setdefault("permissions", {}), "allow", [f"mcp__MemorAIse__{t}" for t in connect.WITHOUT_ASKING], yes)
    if not data["permissions"]:
        del data["permissions"]


def say(what, text):
    if what != "stop":
        event = {"start": "SessionStart", "message": "UserPromptSubmit", "work": "PostToolUse"}[what]
        return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}
    return {"decision": "block", "reason": text}
