"""Write role-scoped DSH overrides into a caller-owned temporary home."""
from dataclasses import dataclass
from pathlib import Path
import os
import json
import sys

_ERROR_TOOL_IDS = (
    "tool-plugin-manager", "tool-working-directory", "tool-bash", "tool-pwsh",
    "tool-jobs", "tool-fs", "tool-fs-search", "tool-skill",
    "tool-subagent-control", "tool-subagent-list-agents", "tool-subagent",
    "tool-subagent-fork", "tool-workflow", "tool-todo", "tool-goal", "tool-web",
    "tool-result-pruner", "mcp-resources",
)
_MATERIAL_DENY_IDS = (
    "tool-plugin-manager", "tool-pwsh", "tool-jobs",
    "tool-subagent-control", "tool-subagent-list-agents", "tool-subagent",
    "tool-subagent-fork", "tool-workflow", "tool-todo", "tool-goal", "tool-web",
)


@dataclass(frozen=True)
class ToolPolicy:
    role: str
    patch_path: str
    disabled_tool_ids: tuple[str, ...]
    sandbox_mode: str | None


def _model_supports_image() -> bool:
    return (os.environ.get("ZHIJUAN_MODEL_SUPPORTS_IMAGE") or "1").strip().lower() not in {"0", "false", "no", "off"}


def model_capability_rows(model_id: str | None) -> list[str]:
    """Declare text+image input modalities for the configured custom model on llm-deepseek."""
    target = (model_id or "").strip()
    if not target or not _model_supports_image():
        return []
    entries = [{"id": target, "name": target, "contextWindow": 1048576, "inputModalities": ["text", "image"]}]
    if target != "deepseek-flash":
        entries.append({
            "id": "deepseek-flash", "name": "DeepSeek-V4.1-Flash",
            "contextWindow": 1048576, "inputModalities": ["text", "image"],
        })
    return [
        "- id: llm-deepseek\n  config:\n    models: " + json.dumps(entries, ensure_ascii=False),
    ]


def write_model_capability_patch(dsh_home: str | os.PathLike[str], model_id: str | None, *,
                                 protocol: str | None = None, base_url: str | None = None) -> str | None:
    """Write a minimal cordis.patch.yml declaring image capability & protocol for unrestricted DSH launches."""
    from .protocol import active_protocol, pi_ai_patch_rows
    proto = protocol if protocol is not None else active_protocol()
    rows = model_capability_rows(model_id) + pi_ai_patch_rows(proto, model_id, base_url)
    if not rows:
        return None
    root = Path(dsh_home).resolve()
    root.mkdir(parents=True, exist_ok=True)
    patch = root / "cordis.patch.yml"
    if patch.exists():
        raise FileExistsError("DSH home patch already exists")
    patch.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return str(patch)


def prepare_tool_policy(dsh_home: str | os.PathLike[str], role: str,
                        workspace_root: str | os.PathLike[str] | None = None,
                        dsh_bin: str | os.PathLike[str] | None = None, *, externally_confined: bool = False,
                        model_id: str | None = None, protocol: str | None = None,
                        base_url: str | None = None) -> ToolPolicy:
    """Create the `$DSH_HOME/cordis.patch.yml` layer for one fresh DSH_HOME.

    DSH applies the home patch after bundle and profile patches. The directory
    must be private to this task; existing files are rejected to avoid clobbering.
    Standalone callers keep the native workspace sandbox. externally_confined is
    reserved for BoundedDshClient, whose mandatory outer OS policy denies writes
    to materials and blocks unrelated files and network destinations.
    """
    root = Path(dsh_home).resolve()
    root.mkdir(parents=True, exist_ok=True)
    patch = root / "cordis.patch.yml"
    if patch.exists():
        raise FileExistsError("DSH home patch already exists")
    if role == "error_explainer":
        disabled, mode = _ERROR_TOOL_IDS, None
    elif role == "material_understanding":
        # Do not include the staged material directory in this write root.
        disabled, mode = _MATERIAL_DENY_IDS, "danger-full-access" if externally_confined else "workspace-write"
    elif role == "layout_visual_reviewer":
        # Native file/Office tools must write layout_edits.json inside the
        # isolated workspace only; network/subagent/web tools stay disabled and
        # the outer OS policy denies materials and unrelated paths.
        disabled = (*_MATERIAL_DENY_IDS, "tool-bash", "tool-working-directory",
                    "tool-skill", "workspace-dependencies", "skill-office")
        mode = "workspace-write"
    elif role == "presentation_author" and externally_confined:
        disabled = (*_MATERIAL_DENY_IDS, "tool-working-directory", "workspace-dependencies", "skill-office")
        mode = "danger-full-access"  # The mandatory outer sandbox confines the CLI and its children.
    elif role == "word_layout_editor":
        # Only our constrained stdio MCP server (word_layout) is exposed; all
        # built-in shell, web, filesystem, and Office plugins are disabled.
        disabled = (*_ERROR_TOOL_IDS, "workspace-dependencies", "skill-office")
        mode = None
    else:
        raise ValueError("unsupported restricted DSH role")
    rows = [f"- id: {plugin_id}\n  disabled: true" for plugin_id in disabled]
    rows.extend(model_capability_rows(model_id))
    from .protocol import active_protocol, pi_ai_patch_rows
    rows.extend(pi_ai_patch_rows(protocol if protocol is not None else active_protocol(), model_id, base_url))
    if role == "word_layout_editor":
        ws_root = Path(workspace_root or dsh_home).resolve()
        mcp_args = json.dumps(["-m", "services.word_layout_agent.mcp_server", "--workspace", str(ws_root)])
        rows.append(
            "- insert:\n"
            "    - id: mcp-word-layout\n"
            "      name: '@deepseek-ai/dsh-mcp-client'\n"
            "      config:\n"
            "        serverName: word_layout\n"
            "        transport: stdio\n"
            f"        command: {json.dumps(sys.executable)}\n"
            f"        args: {mcp_args}\n"
            "        failOnStartupError: true\n"
            "        toolCallTimeoutMs: 30000"
        )
    if mode:
        root = Path(workspace_root or dsh_home).resolve()
        rows.append(f"- id: sandbox-policy\n  config:\n    mode: {mode}\n    workspaceRoot: '{root}'")
        if role not in {"layout_visual_reviewer", "presentation_author"}:
            rows.extend(_office_overrides(dsh_bin))
    patch.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return ToolPolicy(role, str(patch), tuple(disabled), mode)


def _office_overrides(dsh_bin: str | os.PathLike[str] | None) -> list[str]:
    from .office_runtime import office_configuration
    runtime, assets = office_configuration(dsh_bin)
    return [
        "- id: workspace-dependencies\n  disabled: false\n  config:\n    source: " + json.dumps(str(runtime)),
        "- id: skill-office\n  disabled: false\n  config:\n    assetRoot: " + json.dumps(str(assets)) +
        "\n    pythonEnvironment: workspace-dependencies",
    ]
