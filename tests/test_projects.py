from datetime import date, timedelta


def test_create_and_read_project(client):
    res = client.post("/api/v1/projects", json={"name": "ERP rollout"})
    assert res.status_code == 201
    body = res.json()
    assert body["name"] == "ERP rollout"
    assert body["description"] is None

    res = client.get(f"/api/v1/projects/{body['id']}")
    assert res.status_code == 200
    assert res.json()["name"] == "ERP rollout"


def test_duplicate_project_name_conflicts(client, project):
    res = client.post("/api/v1/projects", json={"name": project["name"]})
    assert res.status_code == 409


def test_project_validation(client):
    assert client.post("/api/v1/projects", json={"name": ""}).status_code == 422
    assert client.post("/api/v1/projects", json={}).status_code == 422


def test_list_projects_with_search_and_pagination(client):
    for name in ["Alpha", "Beta", "Alpine", "Gamma"]:
        client.post("/api/v1/projects", json={"name": name})

    res = client.get("/api/v1/projects", params={"search": "al"})
    assert res.json()["total"] == 2

    res = client.get("/api/v1/projects", params={"limit": 2, "offset": 2})
    body = res.json()
    assert body["total"] == 4
    assert [p["name"] for p in body["items"]] == ["Alpine", "Gamma"]


def test_update_project(client, project):
    res = client.patch(f"/api/v1/projects/{project['id']}", json={"description": "Updated"})
    assert res.status_code == 200
    assert res.json()["description"] == "Updated"
    assert res.json()["name"] == project["name"]


def test_update_project_to_existing_name_conflicts(client, project):
    other = client.post("/api/v1/projects", json={"name": "Other"}).json()
    res = client.patch(f"/api/v1/projects/{other['id']}", json={"name": project["name"]})
    assert res.status_code == 409


def test_delete_project_cascades_to_tasks(client, project):
    task = client.post("/api/v1/tasks", json={"project_id": project["id"], "title": "Draft specs"}).json()

    assert client.delete(f"/api/v1/projects/{project['id']}").status_code == 204
    assert client.get(f"/api/v1/projects/{project['id']}").status_code == 404
    assert client.get(f"/api/v1/tasks/{task['id']}").status_code == 404


def test_missing_project_returns_404(client):
    assert client.get("/api/v1/projects/999").status_code == 404
    assert client.patch("/api/v1/projects/999", json={"name": "x"}).status_code == 404
    assert client.delete("/api/v1/projects/999").status_code == 404
    assert client.get("/api/v1/projects/999/stats").status_code == 404


def test_project_stats(client, project):
    pid = project["id"]
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    client.post("/api/v1/tasks", json={"project_id": pid, "title": "A", "status": "done"})
    client.post("/api/v1/tasks", json={"project_id": pid, "title": "B", "status": "in_progress"})
    client.post("/api/v1/tasks", json={"project_id": pid, "title": "C", "due_date": yesterday})
    client.post("/api/v1/tasks", json={"project_id": pid, "title": "D", "status": "done", "due_date": yesterday})

    stats = client.get(f"/api/v1/projects/{pid}/stats").json()
    assert stats["total_tasks"] == 4
    assert stats["by_status"] == {"todo": 1, "in_progress": 1, "done": 2}
    assert stats["overdue"] == 1  # done tasks are never overdue
    assert stats["completion_rate"] == 0.5


def test_project_stats_empty(client, project):
    stats = client.get(f"/api/v1/projects/{project['id']}/stats").json()
    assert stats["total_tasks"] == 0
    assert stats["completion_rate"] == 0.0
