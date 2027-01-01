"""Claude Code reads the project's .mcp.json. Its own answers for a project are in .claude/settings.local.json."""
import connect

NAME = "Claude Code"
READS_MCP_JSON = True
RECOVERS = True          # an open session takes the tools as soon as they work again
SESSION = "CLAUDE_CODE_SESSION_ID"      # where it tells the MCP servers which session they work for
FOLDER = connect.settings_folder(".claude", "CLAUDE_CONFIG_DIR")


def add(program, project):
    problem = None
    try:
        answer(project, True)
    except connect.Problem as e:            # Claude Code then asks before it uses MemorAIse!, so everything else is still worth doing
        problem = e
    connect.ignore(project, "**/.claude/settings.local.json")
    connect.run(program, "mcp", "remove", "--scope", "user", "MemorAIse")       # from before 0.13; fails if there is none
    connect.json_hooks(FOLDER / "settings.json", "claude", True, working=True)
    connect.set_skills(FOLDER / "skills", True)
    if problem:
        raise problem


def remove(program, project):
    if project:
        answer(project, False)
    connect.run(program, "mcp", "remove", "--scope", "user", "MemorAIse")
    connect.json_hooks(FOLDER / "settings.json", "claude", False)
    connect.set_skills(FOLDER / "skills", False)


def answer(project, yes):
    """What Claude Code would ask: whether to use the server in .mcp.json, and whether its tools may run."""
    def change(data):
        connect.keep_in(data, "enabledMcpjsonServers", ["MemorAIse"], yes)
        connect.keep_in(data, "disabledMcpjsonServers", ["MemorAIse"], not yes)
        connect.keep_in(data.setdefault("permissions", {}), "allow", [f"mcp__MemorAIse__{t}" for t in connect.WITHOUT_ASKING], yes)
        if not data["permissions"]:
            del data["permissions"]
    connect.edit_json(project / ".claude" / "settings.local.json", change)


def say(what, text):
    if what != "stop":
        event = {"start": "SessionStart", "message": "UserPromptSubmit", "work": "PostToolUse"}[what]
        return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}
    return {"decision": "block", "reason": text}
