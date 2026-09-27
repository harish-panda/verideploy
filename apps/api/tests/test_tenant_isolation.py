from conftest import PLATFORM_HEADERS


def test_other_tenant_cannot_read_release(client, release):
    beta = client.post(
        "/api/v1/tenants", headers=PLATFORM_HEADERS, json={"slug": "beta", "name": "Beta Team"}
    ).json()
    beta_headers = {"X-Tenant-ID": beta["id"], "X-Actor-ID": "beta-user"}

    response = client.get(f"/api/v1/releases/{release['id']}", headers=beta_headers)

    assert response.status_code == 404
    assert response.json()["detail"] == "Release not found"


def test_missing_tenant_context_is_rejected(client):
    response = client.get("/api/v1/audit-events")
    assert response.status_code == 401


def test_release_list_contains_only_current_tenant(client, headers, release):
    beta = client.post(
        "/api/v1/tenants", headers=PLATFORM_HEADERS, json={"slug": "list-beta", "name": "List Beta"}
    ).json()
    beta_headers = {"X-Tenant-ID": beta["id"], "X-Actor-ID": "beta", "X-Role": "viewer"}

    alpha_releases = client.get("/api/v1/releases", headers=headers).json()
    beta_releases = client.get("/api/v1/releases", headers=beta_headers).json()

    assert [item["id"] for item in alpha_releases] == [release["id"]]
    assert beta_releases == []
