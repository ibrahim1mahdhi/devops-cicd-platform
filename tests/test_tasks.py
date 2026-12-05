def test_create_task_defaults(client, project):
    res = client.post("/api/v1/tasks", json={"project_id": project["id"], "title": "Set up CI"})
    assert res.status_code == 201
    body = res.json()
    assert body["status"] == "todo"
    assert body["priority"] == "medium"
    assert body["due_date"] is None


def test_create_task_for_unknown_project(client):
    res = client.post("/api/v1/tasks", json={"project_id": 999, "title": "Orphan"})
    assert res.status_code == 404


def test_task_validation(client, project):
    pid = project["id"]
    invalid = [
        {"project_id": pid, "title": ""},
        {"project_id": pid, "title": "x", "status": "blocked"},
        {"project_id": pid, "title": "x", "due_date": "not-a-date"},
    ]
    for payload in invalid:
        assert client.post("/api/v1/tasks", json=payload).status_code == 422


def test_filter_tasks(client, project):
    pid = project["id"]
    other = client.post("/api/v1/projects", json={"name": "Other"}).json()["id"]
    client.post("/api/v1/tasks", json={"project_id": pid, "title": "A", "priority": "high"})
    client.post("/api/v1/tasks", json={"project_id": pid, "title": "B", "status": "done"})
    client.post("/api/v1/tasks", json={"project_id": other, "title": "C", "priority": "high"})

    assert client.get("/api/v1/tasks").json()["total"] == 3
    assert client.get("/api/v1/tasks", params={"project_id": pid}).json()["total"] == 2
    assert client.get("/api/v1/tasks", params={"status": "done"}).json()["total"] == 1
    high = client.get("/api/v1/tasks", params={"priority": "high", "project_id": pid}).json()
    assert [t["title"] for t in high["items"]] == ["A"]


def test_update_task_partial(client, project):
    task = client.post("/api/v1/tasks", json={"project_id": project["id"], "title": "Write tests"}).json()
    res = client.patch(f"/api/v1/tasks/{task['id']}", json={"status": "in_progress"})
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "in_progress"
    assert body["title"] == "Write tests"


def test_delete_task(client, project):
    task = client.post("/api/v1/tasks", json={"project_id": project["id"], "title": "Temp"}).json()
    assert client.delete(f"/api/v1/tasks/{task['id']}").status_code == 204
    assert client.get(f"/api/v1/tasks/{task['id']}").status_code == 404


def test_missing_task_returns_404(client):
    assert client.get("/api/v1/tasks/999").status_code == 404
    assert client.patch("/api/v1/tasks/999", json={"title": "x"}).status_code == 404
    assert client.delete("/api/v1/tasks/999").status_code == 404
