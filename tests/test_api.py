from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import secrets

@unittest.skipUnless(find_spec("fastapi") and find_spec("httpx"),"API extra")
class ServiceTests(unittest.TestCase):
    def test_scoped_crud_search_context_and_conflict(self):
        from fastapi.testclient import TestClient
        from smriti.api import create_app
        from smriti import MemoryStore
        tokens=[secrets.token_hex(20) for _ in range(3)]
        headers=[{"Authorization":"Bearer "+token} for token in tokens]
        with TemporaryDirectory() as tmp:
            store=MemoryStore(Path(tmp)/"db")
            app=create_app(store,dict(zip(tokens,[("team","a"),("team","b"),("else","a")])))
            with TestClient(app) as c:
                payload={"content":"The CEO joined.","idempotency_key":"x"}
                self.assertEqual(c.post("/v1/memories",json=payload).status_code,401)
                r=c.post("/v1/memories",json=payload,headers=headers[0]).json()
                key="/v1/memories/"+r["memory_id"]
                self.assertEqual(c.post("/v1/memories",json=payload,headers=headers[0]).json(),r)
                self.assertEqual(c.post("/v1/memories",json={**payload,"content":"Other"},headers=headers[0]).status_code,409)
                for h in headers[1:]:
                    self.assertEqual(c.get(key,headers=h).status_code,404)
                    self.assertEqual(c.delete(key,headers=h).status_code,404)
                    self.assertEqual(c.post("/v1/search",headers=h,json={"query":"CEO"}).json(),[])
                    self.assertEqual(c.patch(key,headers=h,json={"expected_version":1,"content":"changed"}).status_code,404)
                self.assertEqual(c.post("/v1/context",headers=headers[0],json={"query":"CEO"}).json()["items"][0]["text"],r["content"])
                self.assertEqual(c.patch(key,headers=headers[0],json={"expected_version":1,"content":"new CEO"}).json()["version"],2)
                self.assertEqual(len(c.get(key+"/history",headers=headers[0]).json()),2)
                self.assertEqual(c.delete(key,headers=headers[0]).status_code,204)
                self.assertEqual(c.get(key,headers=headers[0]).status_code,404)
