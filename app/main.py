from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import settings
from app.routers import auth, inference, system


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Заглушка для коннекта к бд
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

app.include_router(system.router)
app.include_router(auth.router)
app.include_router(inference.router)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.APP_HOST,
        port=settings.APP_PORT,
        reload=True,
    )
