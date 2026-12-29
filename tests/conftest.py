import io
import zipfile

import pytest

from backend.app import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app(tmp_path)
    app.testing = True
    c = app.test_client()
    c.environ_base["HTTP_X_TESTPILOT"] = "1"
    return c


def package(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    buf.seek(0)
    return buf


def upload(c, files):
    return c.post("/api/projects", data={"file": (package(files), "demo.zip")})
