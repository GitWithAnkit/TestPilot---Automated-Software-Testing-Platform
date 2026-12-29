from conftest import upload

from backend.analyze import inspect


def test_graph(client):
    p = upload(
        client,
        {
            "api/__init__.py": "",
            "api/main.py": """from fastapi import FastAPI
from .db import save as store
app=FastAPI()
@app.api_route('/items',methods=['POST','PUT'])
def add(x:int):return store(x)
""",
            "api/db.py": """def save(x):
 db.execute('INSERT INTO items VALUES (?)',(x,))
 return save(x) if x else None
""",
        },
    )
    a = client.post("/api/projects/" + p.json["id"] + "/analysis").json["data"]
    assert a["flows"][1]["database"][0]["table"] == "items"
    assert any(c["recursive"] for c in a["calls"])
    assert a["apps"][0]["framework"] == "FastAPI"


def test_cross_module():
    a = inspect(
        {
            "a.py": b"import b as lib\ndef f():return lib.g()",
            "b.py": b"class A:\n def f(self):return self.g()\n def g(self):pass\ndef g():pass",
            "urls.py": b'urlpatterns=[path("a/",views.a)]',
            "bad.py": b"def ",
        }
    )
    assert {c["target"] for c in a["calls"]} == {"b.g", "b.A.g"}
    assert a["routes"][0]["framework"] == "Django"
    assert a["unresolved"]
