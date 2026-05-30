import logging

from fastapi import APIRouter, Depends, HTTPException, Request

from swarm.api.auth.dependencies import require_platform_admin
from swarm.api.models.docs import MetaResponse, SearchResponse, SectionResponse, TreeNode
from swarm.api.services.docs import DocsService
from swarm.database.models.user import User

logger = logging.getLogger(__name__)
router = APIRouter()


def _service(request: Request) -> DocsService:
    svc = getattr(request.app.state, "docs_service", None)
    if svc is None:
        raise HTTPException(status_code=503, detail="Docs service not initialized")
    return svc


@router.get("/docs/tree", response_model=list[TreeNode])
async def get_docs_tree(
    request: Request,
    _user: User = Depends(require_platform_admin),
) -> list[TreeNode]:
    return _service(request).get_tree()


@router.get("/docs/section/{slug:path}", response_model=SectionResponse)
async def get_docs_section(
    slug: str,
    request: Request,
    _user: User = Depends(require_platform_admin),
) -> SectionResponse:
    result = _service(request).get_section(slug)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Section '{slug}' not found")
    return result


@router.get("/docs/search", response_model=SearchResponse)
async def search_docs(
    q: str,
    request: Request,
    limit: int = 20,
    _user: User = Depends(require_platform_admin),
) -> SearchResponse:
    hits = _service(request).search(q, limit=min(limit, 50))
    return SearchResponse(hits=hits, query=q, total=len(hits))


@router.get("/docs/meta", response_model=MetaResponse)
async def get_docs_meta(
    request: Request,
    _user: User = Depends(require_platform_admin),
) -> MetaResponse:
    return _service(request).meta()


@router.post("/docs/reindex", status_code=200)
async def reindex_docs(
    request: Request,
    _user: User = Depends(require_platform_admin),
) -> dict:
    svc = _service(request)
    svc.reindex()
    logger.info("Docs reindex triggered via API; %d sections loaded", len(svc._sections))
    return {"status": "ok", "doc_count": len(svc._sections)}
