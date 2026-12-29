import stat
import zipfile

import pytest
from conftest import upload


@pytest.mark.parametrize(
    "files",
    [
        {"../bad.py": ""},
        {"/a.py": ""},
        {"x.py": "", "X.py": ""},
        {"a.txt": ""},
        {".env": "", "a.py": ""},
        {"a.py": "A" * 2100000},
        {"a.py": "", "a.py/b.py": ""},
    ],
)
def test_bad(client, files):
    assert upload(client, files).status_code in (400, 422)


def test_link(client):
    f = zipfile.ZipInfo("a.py")
    f.external_attr = (stat.S_IFLNK | 0o777) << 16
    assert upload(client, {f: "a"}).status_code == 400


def test_lifecycle(client):
    p = upload(client, {"app.py": "pass"}).json
    assert client.get("/api/projects").json["projects"][0]["id"] == p["id"]
    uri = "/api/projects/" + p["id"]
    assert client.delete(uri).status_code == 200
    assert client.get(uri).status_code == 404
