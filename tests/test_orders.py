from fastapi.testclient import TestClient


def _create_product(client: TestClient, name: str, price: float, stock: int) -> dict:
    resp = client.post(
        "/api/v1/products",
        json={
            "name": name,
            "description": f"{name} description",
            "category": "electronics",
            "price": price,
            "stock": stock,
        },
    )
    assert resp.status_code == 201
    return resp.json()


def test_create_list_and_get_order(client: TestClient) -> None:
    p1 = _create_product(client, "USB-C Hub", 250000.0, 10)
    p2 = _create_product(client, "Webcam HD", 500000.0, 5)

    order_resp = client.post(
        "/api/v1/orders",
        json={
            "customer_name": "Ryandra",
            "customer_email": "ryandra@nutech.local",
            "items": [
                {"product_id": p1["id"], "quantity": 2},
                {"product_id": p2["id"], "quantity": 1},
            ],
        },
    )
    assert order_resp.status_code == 201
    order = order_resp.json()
    assert order["status"] == "confirmed"
    assert order["total_amount"] == 1000000.0
    assert len(order["items"]) == 2

    assert client.get(f"/api/v1/products/{p1['id']}").json()["stock"] == 8
    assert client.get(f"/api/v1/products/{p2['id']}").json()["stock"] == 4

    list_resp = client.get("/api/v1/orders")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    get_resp = client.get(f"/api/v1/orders/{order['id']}")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == order["id"]


def test_order_unknown_product_or_order(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/orders",
        json={
            "customer_name": "Ikhsan",
            "customer_email": "ikhsan@nutech.local",
            "items": [{"product_id": 999, "quantity": 1}],
        },
    )
    assert resp.status_code == 404
    assert client.get("/api/v1/orders/999").status_code == 404


def test_order_insufficient_stock_does_not_deduct_inventory(client: TestClient) -> None:
    p1 = _create_product(client, "SSD 1TB", 1200000.0, 5)
    p2 = _create_product(client, "RAM 16GB", 800000.0, 2)

    resp = client.post(
        "/api/v1/orders",
        json={
            "customer_name": "Alexander",
            "customer_email": "alex@nutech.local",
            "items": [
                {"product_id": p1["id"], "quantity": 1},
                {"product_id": p2["id"], "quantity": 5},
            ],
        },
    )
    assert resp.status_code == 400
    assert "Insufficient stock" in resp.json()["detail"]

    # Ensure atomic behavior: first product stock remains untouched
    assert client.get(f"/api/v1/products/{p1['id']}").json()["stock"] == 5
    assert client.get(f"/api/v1/products/{p2['id']}").json()["stock"] == 2
