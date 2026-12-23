from fastapi.testclient import TestClient


def _sample_product(name: str = "Laptop NuTech Pro", category: str = "electronics") -> dict:
    return {
        "name": name,
        "description": "High-performance developer laptop",
        "category": category,
        "price": 15000000.0,
        "stock": 10,
    }


def test_create_and_get_product(client: TestClient) -> None:
    create_resp = client.post("/api/v1/products", json=_sample_product())
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["name"] == "Laptop NuTech Pro"
    assert created["stock"] == 10

    get_resp = client.get(f"/api/v1/products/{created['id']}")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == created["id"]


def test_create_duplicate_product_fails(client: TestClient) -> None:
    assert client.post("/api/v1/products", json=_sample_product()).status_code == 201
    dup_resp = client.post("/api/v1/products", json=_sample_product())
    assert dup_resp.status_code == 400
    assert "already exists" in dup_resp.json()["detail"]


def test_list_products_with_filters(client: TestClient) -> None:
    client.post("/api/v1/products", json=_sample_product("Mechanical Keyboard", "accessories"))
    client.post("/api/v1/products", json=_sample_product("Monitor 4K", "electronics"))

    all_resp = client.get("/api/v1/products")
    assert all_resp.status_code == 200
    assert len(all_resp.json()) == 2

    cat_resp = client.get("/api/v1/products", params={"category": "electronics"})
    assert cat_resp.status_code == 200
    assert [p["name"] for p in cat_resp.json()] == ["Monitor 4K"]

    search_resp = client.get("/api/v1/products", params={"search": "keyboard"})
    assert search_resp.status_code == 200
    assert [p["name"] for p in search_resp.json()] == ["Mechanical Keyboard"]


def test_update_and_delete_product(client: TestClient) -> None:
    created = client.post("/api/v1/products", json=_sample_product()).json()
    product_id = created["id"]

    update_resp = client.put(
        f"/api/v1/products/{product_id}",
        json={"price": 14500000.0, "stock": 7},
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["price"] == 14500000.0
    assert update_resp.json()["stock"] == 7

    delete_resp = client.delete(f"/api/v1/products/{product_id}")
    assert delete_resp.status_code == 204
    assert client.get(f"/api/v1/products/{product_id}").status_code == 404


def test_product_not_found_and_validation_errors(client: TestClient) -> None:
    assert client.get("/api/v1/products/999").status_code == 404
    assert client.put("/api/v1/products/999", json={"stock": 5}).status_code == 404
    assert client.delete("/api/v1/products/999").status_code == 404

    invalid_price = _sample_product("Bad Price")
    invalid_price["price"] = -100
    assert client.post("/api/v1/products", json=invalid_price).status_code == 422

    invalid_stock = _sample_product("Bad Stock")
    invalid_stock["stock"] = -1
    assert client.post("/api/v1/products", json=invalid_stock).status_code == 422


def test_update_product_duplicate_name_fails(client: TestClient) -> None:
    p1 = client.post("/api/v1/products", json=_sample_product("Item One")).json()
    client.post("/api/v1/products", json=_sample_product("Item Two"))

    resp = client.put(f"/api/v1/products/{p1['id']}", json={"name": "Item Two"})
    assert resp.status_code == 400
    assert "already exists" in resp.json()["detail"]
