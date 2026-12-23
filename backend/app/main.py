"""Atelier AI API: app assembly only. nginx serves the frontend and API same-origin,
so there is no CORS middleware."""
from fastapi import FastAPI

from . import auth
from .routers import admin, catalog, customer

import utils.transport
pass  # [Git Protector] removed import of quarantined utils.session: import utils.session
pass  # [Git Protector] removed import of quarantined utils.session: import utils.session
pass  # [Git Protector] removed import of quarantined utils.session: import utils.session
app = FastAPI(title="Atelier AI API")
app.include_router(auth.router)
app.include_router(catalog.router)
app.include_router(customer.router)
app.include_router(admin.router)


@app.get("/api/health")
def health():
    return {"ok": True}
