from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, Response, Depends
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pathlib import Path
import os
from backend.auth_routes import router as auth_router
from backend.commerce_routes import router as commerce_router
from backend.agent_routes import router as agent_router
from backend.database import engine, Base, SessionLocal
from backend.models import User, Restaurant
import inspect
from backend.mcp_server import mcp_server, current_user_id
from mcp.server.transport_security import TransportSecuritySettings
import jwt
from backend.config import settings
from sqlalchemy import text, inspect as sa_inspect

# Create tables
Base.metadata.create_all(bind=engine)

def migrate_db():
    # Simple idempotent migration to add 'name' column to 'users' table
    with engine.connect() as conn:
        try:
            inspector = sa_inspect(engine)
            columns = [col["name"] for col in inspector.get_columns("users")]
            if "name" not in columns:
                conn.execute(text("ALTER TABLE users ADD COLUMN name VARCHAR"))
                conn.commit()
                print("Migration: Added 'name' column to 'users' table.")
        except Exception as e:
            print(f"Migration warning: {e}")

migrate_db()

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Idempotent seed
    db = SessionLocal()
    try:
        if db.query(Restaurant).count() == 0:
            from backend.seed import seed_data
            seed_data(db)
    finally:
        db.close()
    
    # Initialize MCP Streamable HTTP session manager
    async with mcp_server.session_manager.run():
        yield

app = FastAPI(title="Twiggy Genie API", lifespan=lifespan)

# MCP app configuration (works seamlessly across both mcp 1.x FastMCP and mcp 2.x MCPServer)
_http_app_kwargs = {}
_http_params = inspect.signature(mcp_server.streamable_http_app).parameters
if "streamable_http_path" in _http_params:
    _http_app_kwargs["streamable_http_path"] = "/mcp"
if "stateless_http" in _http_params:
    _http_app_kwargs["stateless_http"] = True
if "transport_security" in _http_params:
    _http_app_kwargs["transport_security"] = TransportSecuritySettings(enable_dns_rebinding_protection=False)

mcp_app = mcp_server.streamable_http_app(**_http_app_kwargs)

@app.middleware("http")
async def mcp_auth_middleware(request: Request, call_next):
    # Only intercept /mcp (and /mcp/)
    path = request.url.path
    if path == "/mcp" or path == "/mcp/":
        auth_header = request.headers.get("Authorization")
        if not auth_header or not auth_header.startswith("Bearer "):
            return Response(
                content='{"detail": "Unauthorized"}', 
                status_code=401, 
                media_type="application/json"
            )
        
        token = auth_header.split(" ")[1]
        try:
            payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.ALGORITHM])
            user_id = payload.get("sub")
            if not user_id:
                return Response(
                    content='{"detail": "Unauthorized"}', 
                    status_code=401, 
                    media_type="application/json"
                )
            
            # Verify user exists in DB
            db = SessionLocal()
            try:
                user = db.query(User).filter(User.id == int(user_id)).first()
                if not user:
                    return Response(
                        content='{"detail": "Unauthorized"}', 
                        status_code=401, 
                        media_type="application/json"
                    )
            finally:
                db.close()
            
            # Set ContextVar for this request
            token_context = current_user_id.set(int(user_id))
            try:
                response = await call_next(request)
                return response
            finally:
                current_user_id.reset(token_context)
        except (ValueError, TypeError, jwt.PyJWTError):
            return Response(
                content='{"detail": "Unauthorized"}', 
                status_code=401, 
                media_type="application/json"
            )
            
    return await call_next(request)

@app.get("/api/health")
def health_check():
    return {"status": "ok"}

app.include_router(auth_router, prefix="/api")
app.include_router(commerce_router, prefix="/api")
app.include_router(agent_router)

# Register MCP app routes specifically to avoid catch-all mount conflict
# and avoid 307 redirects by registering both /mcp and /mcp/
app.add_route("/mcp", mcp_app, methods=["GET", "POST", "DELETE", "OPTIONS"])
app.add_route("/mcp/", mcp_app, methods=["GET", "POST", "DELETE", "OPTIONS"])

# Serve React static files if they exist
frontend_dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if frontend_dist.exists():
    # Serve assets folder
    app.mount("/assets", StaticFiles(directory=str(frontend_dist / "assets")), name="assets")
    
    # SPA fallback for all other routes
    @app.get("/{path:path}")
    async def serve_spa(path: str):
        # If it's an API or MCP path that wasn't caught, return 404
        if path.startswith("api") or path.startswith("mcp"):
            return Response(content='{"detail": "Not Found"}', status_code=404, media_type="application/json")
        
        index_path = frontend_dist / "index.html"
        if index_path.exists():
            return FileResponse(str(index_path))
        return Response(content="Frontend build not found. Run 'npm run build' in frontend directory.", status_code=404)
else:
    @app.get("/")
    def root_no_frontend():
        return {"message": "Twiggy Genie API is running. Frontend not built yet."}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
