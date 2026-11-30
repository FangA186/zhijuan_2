"""Explicit teacher-only single-attempt structure binding repair."""
from fastapi import APIRouter, Depends, Header, HTTPException
from services.api.routes.exam_activity_routes import local_teacher
from services.workbench.structure_repair import request_repair
from .workbench_routes import _snapshot

router = APIRouter(prefix='/v1/workbench', dependencies=[Depends(local_teacher)])


@router.post('/sessions/{session_id}/structure-repair')
def structure_repair(session_id: str, if_match: str | None = Header(None, alias='If-Match'),
        idempotency_key: str | None = Header(None, alias='Idempotency-Key')):
    try:
        if not if_match or not if_match.strip('"').isdigit(): raise ValueError('If-Match 必须是会话版本')
        version = int(if_match.strip('"'))
        if version < 1: raise ValueError('会话版本必须为正整数')
        if not idempotency_key or len(idempotency_key) > 200: raise ValueError('Idempotency-Key 必填且最多200字符')
    except ValueError as exc: raise HTTPException(422, str(exc)) from exc
    try: request_repair(session_id, version, idempotency_key)
    except (ValueError, RuntimeError) as exc: raise HTTPException(409, str(exc)) from exc
    except Exception as exc: raise HTTPException(503, '提交结果待核对，请刷新查看当前任务，不要重复提交') from exc
    return _snapshot(session_id)


from pydantic import BaseModel, Field


class NativeMetadataRequest(BaseModel):
    source_sha256: str = Field(pattern=r'^[0-9a-f]{64}$')
    manifest_digest: str = Field(pattern=r'^[0-9a-f]{64}$')


@router.post('/sessions/{session_id}/native-metadata-binding')
def native_metadata_binding(session_id: str, body: NativeMetadataRequest,
        if_match: str | None = Header(None, alias='If-Match')):
    from services.workbench.native_metadata import bind_metadata
    if not if_match or not if_match.strip('"').isdigit() or int(if_match.strip('"')) < 1:
        raise HTTPException(422, 'If-Match 必须是正整数会话版本')
    try:
        bind_metadata(session_id, int(if_match.strip('"')), body.source_sha256, body.manifest_digest)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(409, str(exc)) from exc
    return _snapshot(session_id)


@router.post('/sessions/{session_id}/semantic-rebind')
def semantic_rebind(session_id: str, if_match: str | None = Header(None, alias='If-Match'),
        idempotency_key: str | None = Header(None, alias='Idempotency-Key')):
    if not if_match or not if_match.strip('"').isdigit() or int(if_match.strip('"')) < 1:
        raise HTTPException(422, 'If-Match 必须是正整数会话版本')
    if not idempotency_key or len(idempotency_key) > 200:
        raise HTTPException(422, 'Idempotency-Key 必填且最多200字符')
    from services.workbench.semantic_rebind import request_semantic_rebind
    try: request_semantic_rebind(session_id, int(if_match.strip('"')), idempotency_key)
    except (ValueError, RuntimeError) as exc: raise HTTPException(409, str(exc)) from exc
    except Exception as exc: raise HTTPException(503, '提交结果待核对，请刷新查看任务，不要重复提交') from exc
    return _snapshot(session_id)


from pydantic import ConfigDict, StrictBool


class SemanticRetryRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    previous_job_id: str = Field(min_length=1, max_length=100)
    authorize_new_call: StrictBool


@router.post('/sessions/{session_id}/semantic-rebind-retry')
def semantic_rebind_retry(session_id: str, body: SemanticRetryRequest,
        if_match: str | None = Header(None, alias='If-Match'),
        idempotency_key: str | None = Header(None, alias='Idempotency-Key')):
    if not if_match or not if_match.strip('"').isdigit() or int(if_match.strip('"')) < 1:
        raise HTTPException(422, 'If-Match 必须是正整数会话版本')
    if not idempotency_key or len(idempotency_key) > 200 or body.authorize_new_call is not True:
        raise HTTPException(422, '必须提供Idempotency-Key并明确授权新调用')
    from services.workbench.semantic_retry import request_semantic_retry
    try:
        request_semantic_retry(session_id, int(if_match.strip('"')), idempotency_key,
                               body.previous_job_id, body.authorize_new_call)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(409, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(503, '提交结果待核对，请刷新查看任务，不要重复提交') from exc
    return _snapshot(session_id)


class FailedGenerationRetryRequest(BaseModel):
    abandon_unknown_result: StrictBool = False
    model_config = ConfigDict(extra='forbid')
    generation_job_id: str = Field(min_length=1, max_length=100)
    authorize_new_call: StrictBool


@router.post('/sessions/{session_id}/retry-failed-generation')
def retry_failed_generation(session_id: str, body: FailedGenerationRetryRequest,
        if_match: str | None = Header(None, alias='If-Match'),
        idempotency_key: str | None = Header(None, alias='Idempotency-Key')):
    if not if_match or not if_match.strip('"').isdigit() or int(if_match.strip('"')) < 1:
        raise HTTPException(422, 'If-Match 必须是正整数会话版本')
    if not idempotency_key or len(idempotency_key) > 200 or body.authorize_new_call is not True:
        raise HTTPException(422, '必须提供Idempotency-Key并明确授权新调用')
    from services.workbench.generation_retry import request_failed_generation_retry
    try:
        if body.abandon_unknown_result:
            from services.workbench.generation_replacement import request_replacement
            request_replacement(session_id, int(if_match.strip('"')), idempotency_key,
                                body.generation_job_id, body.authorize_new_call, True)
        else:
            request_failed_generation_retry(session_id, int(if_match.strip('"')), idempotency_key,
                                            body.generation_job_id, body.authorize_new_call)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(409, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(503, '提交结果待核对，请刷新查看任务，不要重复提交') from exc
    return _snapshot(session_id)


@router.post('/sessions/{session_id}/repair-native-generated-shape')
def repair_native_generated_shape(session_id: str, body: FailedGenerationRetryRequest,
        if_match: str | None = Header(None, alias='If-Match'),
        idempotency_key: str | None = Header(None, alias='Idempotency-Key')):
    if not if_match or not if_match.strip('"').isdigit() or int(if_match.strip('"')) < 1:
        raise HTTPException(422, 'If-Match 必须是正整数会话版本')
    if not idempotency_key or len(idempotency_key) > 200 or body.authorize_new_call is not True:
        raise HTTPException(422, '必须提供幂等键并明确授权修复调用')
    from services.workbench.generation_shape_repair import request_shape_repair
    try:
        request_shape_repair(session_id, int(if_match.strip('"')), idempotency_key,
                             body.generation_job_id, body.authorize_new_call)
    except (ValueError, RuntimeError) as exc: raise HTTPException(409, str(exc)) from exc
    except Exception as exc: raise HTTPException(503, '提交结果待核对，请刷新读取，不要重发') from exc
    return _snapshot(session_id)


class LocalFileRetryRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    generation_job_id: str = Field(min_length=1, max_length=100)


@router.post('/sessions/{session_id}/retry-native-files')
def retry_native_files(session_id: str, body: LocalFileRetryRequest,
        if_match: str | None = Header(None, alias='If-Match'),
        idempotency_key: str | None = Header(None, alias='Idempotency-Key')):
    if not if_match or not if_match.strip('"').isdigit() or int(if_match.strip('"')) < 1:
        raise HTTPException(422, 'If-Match 必须是正整数会话版本')
    if not idempotency_key or len(idempotency_key) > 200: raise HTTPException(422, 'Idempotency-Key必填')
    from services.workbench.native_file_retry import retry_native_files as request
    try: request(session_id, int(if_match.strip('"')), idempotency_key, body.generation_job_id)
    except (ValueError, RuntimeError) as exc: raise HTTPException(409, str(exc)) from exc
    return _snapshot(session_id)


class CompletionRetryRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    previous_job_id: str = Field(min_length=1, max_length=100)
    authorize_new_call: StrictBool


@router.post('/sessions/{session_id}/retry-completion')
def retry_completion(session_id: str, body: CompletionRetryRequest,
        if_match: str | None = Header(None, alias='If-Match'),
        idempotency_key: str | None = Header(None, alias='Idempotency-Key')):
    if not if_match or not if_match.strip('"').isdigit() or int(if_match.strip('"')) < 1:
        raise HTTPException(422, 'If-Match 必须是正整数会话版本')
    if not idempotency_key or len(idempotency_key) > 200 or body.authorize_new_call is not True:
        raise HTTPException(422, '必须提供Idempotency-Key并明确授权新调用')
    from services.workbench.completion_retry import request_completion_retry
    try:
        request_completion_retry(session_id, int(if_match.strip('"')), idempotency_key,
                                 body.previous_job_id, body.authorize_new_call)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(409, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(503, '提交结果待核对，请刷新查看当前任务，不要重复提交') from exc
    return _snapshot(session_id)
