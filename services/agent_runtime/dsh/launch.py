"""Choose role-scoped temporary profile and enforce bounded SDK lifetime."""
import tempfile
from .bounded_client import BoundedDshClient
from .client import DshJsonRpcClient
from .protocol import active_protocol, dsh_provider_id, normalize_protocol
from .scope import deadline_ts
from .tool_policy import prepare_tool_policy, write_model_capability_patch


def launch_client(adapter, request, workspace):
    home = tempfile.mkdtemp(prefix='dsh-')
    proto = normalize_protocol(getattr(adapter, 'protocol', None) or active_protocol())
    provider = dsh_provider_id(proto)
    restricted = request.role in {'material_understanding', 'error_explainer', 'layout_visual_reviewer', 'word_layout_editor'} or (request.role == 'draft_author' and bool(request.material_paths))
    proxy = None
    if restricted:
        if request.role == 'word_layout_editor':
            from services.word_layout_agent.workspace_bridge import stage_layout_workspace
            stage_layout_workspace(request.task_ref, workspace)
        from .provider_proxy import ProviderProxy
        proxy = ProviderProxy(adapter.base_url, adapter.api_key, deadline_ts(request), protocol=proto)
        policy_role = request.role if request.role in {'error_explainer', 'layout_visual_reviewer', 'word_layout_editor'} else 'material_understanding'
        try:
            prepare_tool_policy(home, policy_role, workspace, adapter.dsh_bin,
                                externally_confined=True, model_id=adapter.default_model,
                                protocol=proto, base_url=proxy.url)
        except Exception:
            proxy.close()
            raise
    else:
        write_model_capability_patch(home, adapter.default_model, protocol=proto, base_url=adapter.base_url)
    cls = BoundedDshClient if restricted else DshJsonRpcClient
    extra = {'deadline': deadline_ts(request)} if restricted else {}
    try:
        client = cls(home, **extra, cwd=workspace, dsh_bin=adapter.dsh_bin,
                   provider=provider, model=adapter.default_model,
                   reasoning_effort=adapter.reasoning_effort, max_tokens=adapter.max_tokens,
                   base_url=proxy.url if proxy else adapter.base_url,
                   api_key=proxy.token if proxy else adapter.api_key)
    except Exception:
        if proxy:
            proxy.close()
        raise
    client.provider_proxy = proxy
    client.read_only_workspace = (request.role == 'layout_visual_reviewer' and
                                  ((getattr(request, 'input_payload', None) or {}).get('visual_edit_contract') or {}).get('review_only') is True)
    client.allow_repo_python_mcp = (request.role == 'word_layout_editor')
    return client


def close_client(client, request, emit):
    proxy = getattr(client, 'provider_proxy', None)
    try:
        if proxy and proxy.diagnostics:
            emit({'event': 'transport_diagnostic', 'task_ref': request.task_ref,
                  'diagnostics': proxy.diagnostics})
    finally:
        client.shutdown()


def checked_launch(adapter, request, workspace, budget=None, reserved=False):
    """Return an explicit pre-prompt failure and release any reserved budget."""
    from .office_runtime import OfficeResourcesUnavailable
    from services.agent_runtime.contract import AgentResult
    from .adapter import ENGINE
    try:
        return adapter._launch(request, workspace)
    except OfficeResourcesUnavailable:
        result = AgentResult('FAILED', None, (), {}, 'DSH_OFFICE_RESOURCES_UNAVAILABLE',
                             ENGINE, adapter.engine_version, '')
        if reserved and budget is not None:
            budget.settle(request, result)
        return result


def interrupted_result(adapter, request, tracker, exc):
    from services.agent_runtime.contract import AgentResult
    from .adapter import ENGINE
    if request.task_ref in adapter._cancelled:
        return AgentResult("CANCELLED", None, (), tracker.usage, "DSH_CANCELLED",
                   ENGINE, adapter.engine_version, request.task_ref)
    return AgentResult("UNKNOWN", None, (), tracker.usage, f"DSH_INTERRUPTED_UNKNOWN:{str(exc)[:120]}",
               ENGINE, adapter.engine_version, request.task_ref)
