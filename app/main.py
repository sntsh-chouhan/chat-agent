from fastapi import FastAPI

from app.core.config import settings
from app.domains.auth.router import router as auth_router
from app.domains.departments.router import router as departments_router
from app.domains.roles.router import router as roles_router
from app.domains.users.router import router as users_router

app = FastAPI(title=settings.APP_NAME)

app.include_router(auth_router)
app.include_router(users_router)
app.include_router(departments_router)
app.include_router(roles_router)


@app.get("/health")
async def health():
    return {"status": "ok"}
