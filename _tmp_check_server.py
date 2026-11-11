from fastapi.testclient import TestClient

from server.main import app

with TestClient(app) as c:
    for path in ("/health", "/", "/api/categories"):
        try:
            r = c.get(path)
            print(f"{path:20} -> {r.status_code} {r.text[:120]!r}")
        except Exception as e:
            print(f"{path:20} -> EXC {type(e).__name__}: {str(e)[:120]}")

    print("routes:", sorted({getattr(r, "path", str(r)) for r in app.routes})[:40])
