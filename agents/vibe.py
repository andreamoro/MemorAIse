"""Mistral Vibe doesn't read .mcp.json, so the server and the permissions go in its own settings."""
import json, re, sys
import connect

NAME = "Mistral Vibe"
READS_MCP_JSON = False
FOLDER = connect.settings_folder(".vibe", "VIBE_HOME")
OUR_HOOKS = re.compile(r"\n*# MemorAIse! begin\n.*?# MemorAIse! end\n", re.S)
OUR_TOOLS = re.compile(r"\n*^\[tools\.MemorAIse_\w+\][^\[]*", re.M)


def add(program, project):
    remove(program, project)
    connect.run(program, "mcp", "add", "MemorAIse", "--transport", "stdio", "--command", sys.executable, "--arg", str(connect.SELF), must=True)
    connect.edit_text(FOLDER / "config.toml", lambda text: text.rstrip("\n") + "".join(
        f'\n\n[tools.MemorAIse_{tool}]\npermission = "always"' for tool in connect.WITHOUT_ASKING))
    connect.edit_text(FOLDER / "hooks.toml", lambda text: text.rstrip("\n") + "\n\n# MemorAIse! begin\n" + "".join(
        f'[[hooks]]\nname = "MemorAIse-{what}"\ntype = "{kind}"\ncommand = {json.dumps(connect.command(what, "vibe"))}\n'
        for kind, what in (("session_start", "start"), ("pre_agent", "message"), ("post_tool", "work"), ("post_agent", "stop"))) + "# MemorAIse! end")
    connect.set_skills(FOLDER / "skills", True)


def remove(program, project):
    connect.edit_text(FOLDER / "config.toml", lambda text: OUR_TOOLS.sub("\n\n", text))
    connect.run(program, "mcp", "remove", "MemorAIse")      # fails if there is none
    connect.edit_text(FOLDER / "hooks.toml", lambda text: OUR_HOOKS.sub("\n", text))
    connect.set_skills(FOLDER / "skills", False)


def say(what, text):
    if what != "stop":
        return {"hook_specific_output": {"additional_context": text}}
    return {"decision": "deny", "reason": text}
