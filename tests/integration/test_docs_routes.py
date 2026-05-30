import pytest
from httpx import AsyncClient


@pytest.mark.integration
async def test_platform_admin_gets_tree(platform_admin_client: AsyncClient):
    response = await platform_admin_client.get("/api/docs/tree")
    assert response.status_code == 200
    tree = response.json()
    assert isinstance(tree, list)


@pytest.mark.integration
async def test_tree_contains_auto_folder(platform_admin_client: AsyncClient):
    response = await platform_admin_client.get("/api/docs/tree")
    assert response.status_code == 200
    slugs = {node["slug"] for node in response.json()}
    assert "auto" in slugs


@pytest.mark.integration
async def test_tree_auto_has_all_generators(platform_admin_client: AsyncClient):
    response = await platform_admin_client.get("/api/docs/tree")
    assert response.status_code == 200
    auto_node = next((n for n in response.json() if n["slug"] == "auto"), None)
    assert auto_node is not None
    child_slugs = {c["slug"] for c in auto_node["children"]}
    expected = {
        "auto/routes",
        "auto/migrations",
        "auto/env-vars",
        "auto/models",
        "auto/webapp-routes",
        "auto/dependencies",
        "auto/integrations",
    }
    assert expected <= child_slugs


@pytest.mark.integration
async def test_anon_gets_401_on_tree(client: AsyncClient):
    response = await client.get("/api/docs/tree")
    assert response.status_code == 401


@pytest.mark.integration
async def test_admin_gets_403_on_tree(admin_client: AsyncClient):
    response = await admin_client.get("/api/docs/tree")
    assert response.status_code == 403


@pytest.mark.integration
async def test_user_gets_403_on_tree(user_client: AsyncClient):
    response = await user_client.get("/api/docs/tree")
    assert response.status_code == 403


@pytest.mark.integration
async def test_platform_admin_gets_auto_routes_section(platform_admin_client: AsyncClient):
    response = await platform_admin_client.get("/api/docs/section/auto/routes")
    assert response.status_code == 200
    data = response.json()
    assert data["slug"] == "auto/routes"
    assert data["generated"] is True
    assert isinstance(data["body_markdown"], str)
    assert len(data["body_markdown"]) > 0


@pytest.mark.integration
async def test_generated_section_contains_route_table(platform_admin_client: AsyncClient):
    response = await platform_admin_client.get("/api/docs/section/auto/routes")
    assert response.status_code == 200
    body = response.json()["body_markdown"]
    # The routes generator produces a markdown table
    assert "|" in body
    assert "/api/" in body


@pytest.mark.integration
async def test_platform_admin_gets_migrations_section(platform_admin_client: AsyncClient):
    response = await platform_admin_client.get("/api/docs/section/auto/migrations")
    assert response.status_code == 200
    data = response.json()
    assert data["generated"] is True
    # Should list at least 20 migrations
    body = data["body_markdown"]
    assert "Total:" in body


@pytest.mark.integration
async def test_unknown_section_returns_404(platform_admin_client: AsyncClient):
    response = await platform_admin_client.get("/api/docs/section/does-not-exist/at-all")
    assert response.status_code == 404


@pytest.mark.integration
async def test_anon_gets_401_on_section(client: AsyncClient):
    response = await client.get("/api/docs/section/auto/routes")
    assert response.status_code == 401


@pytest.mark.integration
async def test_section_has_neighbors_and_breadcrumbs(platform_admin_client: AsyncClient):
    response = await platform_admin_client.get("/api/docs/section/auto/routes")
    assert response.status_code == 200
    data = response.json()
    assert "neighbors" in data
    assert "breadcrumbs" in data
    # Breadcrumbs: at minimum [Docs, Auto, Routes]
    assert len(data["breadcrumbs"]) >= 2


@pytest.mark.integration
async def test_search_returns_structured_response(platform_admin_client: AsyncClient):
    response = await platform_admin_client.get("/api/docs/search?q=routes")
    assert response.status_code == 200
    data = response.json()
    assert "hits" in data
    assert "query" in data
    assert "total" in data
    assert data["query"] == "routes"
    assert isinstance(data["hits"], list)


@pytest.mark.integration
async def test_search_empty_query_returns_empty_hits(platform_admin_client: AsyncClient):
    response = await platform_admin_client.get("/api/docs/search?q=")
    assert response.status_code == 200
    data = response.json()
    assert data["hits"] == []
    assert data["total"] == 0


@pytest.mark.integration
async def test_anon_gets_401_on_search(client: AsyncClient):
    response = await client.get("/api/docs/search?q=auth")
    assert response.status_code == 401


@pytest.mark.integration
async def test_meta_returns_doc_count(platform_admin_client: AsyncClient):
    response = await platform_admin_client.get("/api/docs/meta")
    assert response.status_code == 200
    data = response.json()
    assert "doc_count" in data
    assert "generated_at" in data
    assert "build_version" in data
    # At minimum the 7 auto sections must be present
    assert data["doc_count"] >= 7


@pytest.mark.integration
async def test_anon_gets_401_on_meta(client: AsyncClient):
    response = await client.get("/api/docs/meta")
    assert response.status_code == 401


@pytest.mark.integration
async def test_reindex_ok_for_platform_admin(platform_admin_client: AsyncClient):
    response = await platform_admin_client.post("/api/docs/reindex")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["doc_count"] >= 7


@pytest.mark.integration
async def test_reindex_requires_platform_admin(admin_client: AsyncClient):
    response = await admin_client.post("/api/docs/reindex")
    assert response.status_code == 403


@pytest.mark.integration
async def test_anon_gets_401_on_reindex(client: AsyncClient):
    response = await client.post("/api/docs/reindex")
    assert response.status_code == 401


@pytest.mark.integration
async def test_integrations_section_lists_live_providers(platform_admin_client: AsyncClient):
    response = await platform_admin_client.get("/api/docs/section/auto/integrations")
    assert response.status_code == 200
    body = response.json()["body_markdown"]
    assert "linkedin" in body.lower()
    assert "hubspot" in body.lower()


@pytest.mark.integration
async def test_env_vars_section_has_swarm_vars(platform_admin_client: AsyncClient):
    response = await platform_admin_client.get("/api/docs/section/auto/env-vars")
    assert response.status_code == 200
    body = response.json()["body_markdown"]
    assert "SWARM_" in body
