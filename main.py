from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.routers import configurations, assessments, students, schools, reports

app = FastAPI(
    title=settings.APP_NAME,
    description="Multi-tenant EdTech assessment platform API",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS — allows the Angular frontend (running on localhost:4200) to call the API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:4200"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register all routers
app.include_router(configurations.router)
app.include_router(assessments.router)
app.include_router(students.router)
app.include_router(schools.router)
app.include_router(reports.router)


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "ok", "app": settings.APP_NAME}
