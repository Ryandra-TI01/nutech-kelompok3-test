from collections.abc import AsyncIterator, Generator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app import services
from app.config import Settings, get_settings
from app.database import Base, check_db_health, create_db_engine, create_session_factory
from app.logging_config import setup_logging
from app.metrics import metrics_response, prometheus_middleware
from app.schemas import (
    HealthResponse,
    OrderCreate,
    OrderResponse,
    ProductCreate,
    ProductResponse,
    ProductUpdate,
)


def create_app(
    settings: Settings | None = None,
    engine: Engine | None = None,
) -> FastAPI:
    """Application factory enabling isolated unit tests and configurable deployments."""
    app_settings = settings or get_settings()
    logger = setup_logging(app_settings.log_level)

    db_engine = engine or create_db_engine(app_settings.database_url)
    session_factory = create_session_factory(db_engine)

    def get_db() -> Generator[Session, None, None]:
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    DbSession = Annotated[Session, Depends(get_db)]

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        Base.metadata.create_all(bind=db_engine)
        logger.info(
            "Starting %s version=%s env=%s",
            app_settings.app_name,
            app_settings.app_version,
            app_settings.app_env,
        )
        yield
        logger.info("Shutting down %s", app_settings.app_name)

    application = FastAPI(
        title=app_settings.app_name,
        version=app_settings.app_version,
        lifespan=lifespan,
    )
    application.middleware("http")(prometheus_middleware)

    @application.get("/")
    def root() -> dict[str, str]:
        return {
            "service": app_settings.app_name,
            "version": app_settings.app_version,
            "environment": app_settings.app_env,
            "status": "running",
        }

    @application.get("/health", response_model=HealthResponse)
    def health(db: DbSession) -> Response:
        db_ok = check_db_health(db)
        payload = HealthResponse(
            status="healthy" if db_ok else "unhealthy",
            database="connected" if db_ok else "disconnected",
            version=app_settings.app_version,
            environment=app_settings.app_env,
        )
        if not db_ok:
            logger.error("Health check failed: database disconnected")
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content=payload.model_dump(),
            )
        return JSONResponse(status_code=status.HTTP_200_OK, content=payload.model_dump())

    @application.get("/metrics")
    def metrics() -> Response:
        return metrics_response()

    @application.get("/api/v1/products", response_model=list[ProductResponse])
    def get_products(
        db: DbSession,
        category: str | None = Query(default=None),
        search: str | None = Query(default=None),
    ) -> list[ProductResponse]:
        products = services.list_products(db, category=category, search=search)
        logger.info("Listed %d products category=%s search=%s", len(products), category, search)
        return products

    @application.post(
        "/api/v1/products",
        response_model=ProductResponse,
        status_code=status.HTTP_201_CREATED,
    )
    def create_product(payload: ProductCreate, db: DbSession) -> ProductResponse:
        try:
            product = services.create_product(db, payload)
        except ValueError as exc:
            logger.warning("Product creation rejected: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
            ) from exc
        logger.info("Created product id=%d name=%s", product.id, product.name)
        return product

    @application.get("/api/v1/products/{product_id}", response_model=ProductResponse)
    def get_product(product_id: int, db: DbSession) -> ProductResponse:
        product = services.get_product(db, product_id)
        if product is None:
            logger.warning("Product not found id=%d", product_id)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Product not found"
            )
        return product

    @application.put("/api/v1/products/{product_id}", response_model=ProductResponse)
    def update_product(
        product_id: int,
        payload: ProductUpdate,
        db: DbSession,
    ) -> ProductResponse:
        try:
            product = services.update_product(db, product_id, payload)
        except ValueError as exc:
            logger.warning("Product update rejected id=%d: %s", product_id, exc)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
            ) from exc
        if product is None:
            logger.warning("Product update target not found id=%d", product_id)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Product not found"
            )
        logger.info("Updated product id=%d", product.id)
        return product

    @application.delete(
        "/api/v1/products/{product_id}",
        status_code=status.HTTP_204_NO_CONTENT,
    )
    def delete_product(product_id: int, db: DbSession) -> Response:
        deleted = services.delete_product(db, product_id)
        if not deleted:
            logger.warning("Product delete target not found id=%d", product_id)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Product not found"
            )
        logger.info("Deleted product id=%d", product_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @application.get("/api/v1/orders", response_model=list[OrderResponse])
    def get_orders(db: DbSession) -> list[OrderResponse]:
        orders = services.list_orders(db)
        logger.info("Listed %d orders", len(orders))
        return orders

    @application.post(
        "/api/v1/orders",
        response_model=OrderResponse,
        status_code=status.HTTP_201_CREATED,
    )
    def create_order(payload: OrderCreate, db: DbSession) -> OrderResponse:
        try:
            order = services.create_order(db, payload)
        except LookupError as exc:
            logger.warning("Order creation failed (missing product): %s", exc)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
            ) from exc
        except ValueError as exc:
            logger.warning("Order creation failed (business rule): %s", exc)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
            ) from exc
        logger.info(
            "Created order id=%d customer=%s total=%.2f",
            order.id,
            order.customer_email,
            order.total_amount,
        )
        return order

    @application.get("/api/v1/orders/{order_id}", response_model=OrderResponse)
    def get_order(order_id: int, db: DbSession) -> OrderResponse:
        order = services.get_order(db, order_id)
        if order is None:
            logger.warning("Order not found id=%d", order_id)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Order not found"
            )
        return order

    @application.get("/api/v1/simulate-error")
    def simulate_error() -> JSONResponse:
        """Intentionally emit an ERROR log and HTTP 500 to test alerting pipelines."""
        logger.error("Simulated server error triggered for alerting test")
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Simulated internal server error for observability testing"},
        )

    return application


app = create_app()
