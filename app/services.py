from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Order, OrderItem, Product
from app.schemas import OrderCreate, ProductCreate, ProductUpdate


def list_products(
    db: Session,
    *,
    category: str | None = None,
    search: str | None = None,
) -> list[Product]:
    """Return products optionally filtered by category or substring match on name."""
    stmt = select(Product).order_by(Product.id)
    if category:
        stmt = stmt.where(Product.category == category)
    if search:
        stmt = stmt.where(Product.name.ilike(f"%{search}%"))
    return list(db.scalars(stmt).all())


def get_product(db: Session, product_id: int) -> Product | None:
    return db.get(Product, product_id)


def create_product(db: Session, payload: ProductCreate) -> Product:
    existing = db.scalar(select(Product).where(Product.name == payload.name))
    if existing is not None:
        raise ValueError(f"Product with name '{payload.name}' already exists")

    product = Product(**payload.model_dump())
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


def update_product(db: Session, product_id: int, payload: ProductUpdate) -> Product | None:
    product = db.get(Product, product_id)
    if product is None:
        return None

    updates = payload.model_dump(exclude_unset=True)
    if "name" in updates and updates["name"] != product.name:
        duplicate = db.scalar(select(Product).where(Product.name == updates["name"]))
        if duplicate is not None:
            raise ValueError(f"Product with name '{updates['name']}' already exists")

    for field, value in updates.items():
        setattr(product, field, value)

    db.commit()
    db.refresh(product)
    return product


def delete_product(db: Session, product_id: int) -> bool:
    product = db.get(Product, product_id)
    if product is None:
        return False

    db.delete(product)
    db.commit()
    return True


def create_order(db: Session, payload: OrderCreate) -> Order:
    """Validate product existence and stock, deduct inventory, and persist order atomically."""
    requested_products: dict[int, Product] = {}
    requested_quantities: dict[int, int] = {}

    for item in payload.items:
        product = requested_products.get(item.product_id) or db.get(Product, item.product_id)
        if product is None:
            raise LookupError(f"Product with id {item.product_id} not found")
        requested_products[item.product_id] = product
        requested_quantities[item.product_id] = (
            requested_quantities.get(item.product_id, 0) + item.quantity
        )

    for product_id, total_qty in requested_quantities.items():
        product = requested_products[product_id]
        if product.stock < total_qty:
            raise ValueError(
                f"Insufficient stock for '{product.name}': available {product.stock}, "
                f"requested {total_qty}"
            )

    order_items: list[OrderItem] = []
    total_amount = 0.0
    for item in payload.items:
        product = requested_products[item.product_id]
        product.stock -= item.quantity
        line_total = round(product.price * item.quantity, 2)
        total_amount += line_total
        order_items.append(
            OrderItem(
                product_id=product.id,
                quantity=item.quantity,
                unit_price=product.price,
            )
        )

    order = Order(
        customer_name=payload.customer_name,
        customer_email=payload.customer_email,
        status="confirmed",
        total_amount=round(total_amount, 2),
        items=order_items,
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


def list_orders(db: Session) -> list[Order]:
    stmt = select(Order).options(selectinload(Order.items)).order_by(Order.id)
    return list(db.scalars(stmt).all())


def get_order(db: Session, order_id: int) -> Order | None:
    stmt = select(Order).options(selectinload(Order.items)).where(Order.id == order_id)
    return db.scalar(stmt)
