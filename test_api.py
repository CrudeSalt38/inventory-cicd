import pytest

from inventory import create_app


@pytest.fixture()
def client(tmp_path):
    app = create_app(str(tmp_path / "test.db"))
    app.config["TESTING"] = True
    return app.test_client()


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.get_json() == {"status": "ok"}


def test_add_and_list(client):
    r = client.post("/items", json={"name": "Router", "quantity": 5})
    assert r.status_code == 201
    assert r.get_json()["name"] == "Router"
    items = client.get("/items").get_json()
    assert items == [{"id": 1, "name": "Router", "quantity": 5}]


def test_duplicate_rejected(client):
    client.post("/items", json={"name": "Switch", "quantity": 1})
    r = client.post("/items", json={"name": "Switch", "quantity": 2})
    assert r.status_code == 409


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"name": "", "quantity": 1},
        {"name": "x", "quantity": -1},
        {"name": "x", "quantity": "5"},
        {"name": "x", "quantity": True},
    ],
)
def test_validation(client, payload):
    assert client.post("/items", json=payload).status_code == 400


def test_update_and_delete(client):
    item_id = client.post("/items", json={"name": "Cable", "quantity": 10}).get_json()["id"]
    r = client.put(f"/items/{item_id}", json={"quantity": 7})
    assert r.status_code == 200 and r.get_json()["quantity"] == 7
    assert client.delete(f"/items/{item_id}").status_code == 204
    assert client.delete(f"/items/{item_id}").status_code == 404
    assert client.put(f"/items/{item_id}", json={"quantity": 1}).status_code == 404
