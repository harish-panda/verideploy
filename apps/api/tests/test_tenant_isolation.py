def test_other_tenant_cannot_read_release(client, release):
    beta = client.post("/api/v1/tenants", json={"slug": "beta", "name": "Beta Team"}).json()
    beta_headers = {"X-Tenant-ID": beta["id"], "X-Actor-ID": "beta-user"}

    response = client.get(f"/api/v1/releases/{release['id']}", headers=beta_headers)

    assert response.status_code == 404
    assert response.json()["detail"] == "Release not found"


def test_missing_tenant_context_is_rejected(client):
    response = client.get("/api/v1/audit-events")
    assert response.status_code == 401
