from fastapi import FastAPI
from backend.auth_routes import router as auth_router
from backend.commerce_routes import router as commerce_router
from backend.database import engine, Base

# Create tables
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Twiggy Genie API")

@app.get("/api/health")
def health_check():
    return {"status": "ok"}

app.include_router(auth_router, prefix="/api")
app.include_router(commerce_router, prefix="/api")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
