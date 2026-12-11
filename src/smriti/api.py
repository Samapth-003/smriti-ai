"""Version 1 REST interface. Tokens bind to one namespace and agent."""
from dataclasses import asdict
import hashlib
import hmac
import json
import os
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .store import ConflictError, MemoryNotFound, MemoryStore, _identifier

class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")

class Ingest(Input):
    content: str = Field(min_length=1,max_length=20000)
    category: Literal["auto","working","episodic","semantic","procedural"] = "semantic"
    source: str | None = Field(default=None,max_length=1000)
    observed_at: str | None = None
    expires_at: str | None = None
    idempotency_key: str | None = Field(default=None,min_length=1,max_length=100)
    claim: dict | None = None

class Revision(Input):
    content: str = Field(min_length=1,max_length=20000)
    expected_version: int = Field(ge=1)
    source: str | None = None
    observed_at: str | None = None

class Search(Input):
    query: str = Field(min_length=1,max_length=1000)
    limit: int = Field(default=5,ge=1,le=100)
    method: Literal["keyword","vector","hybrid","rrf","rerank"] = "hybrid"
    category: str | None = None

class ClaimQuery(Input):
    subject: str
    relation: str
    as_of: str | None = None


def create_app(store=None, bindings=None):
    if bindings is None:
        bindings=json.loads(os.environ.get("SMRITI_BINDINGS","{}"))
    if not isinstance(bindings,dict) or not bindings:
        raise ValueError("Configure SMRITI_BINDINGS with a bearer token mapped to [namespace, agent].")
    principals = {}
    for token, scope in bindings.items():
        if len(token)<24 or not isinstance(scope,(list,tuple)) or len(scope)!=2:
            raise ValueError("Use tokens of at least 24 characters and a two-item scope.")
        principals[hashlib.sha256(token.encode()).digest()] = tuple(_identifier(v,"Scope") for v in scope)
    if store is None:
        store=MemoryStore(os.environ.get("SMRITI_DB",".data/memory.sqlite3"))
    app=FastAPI(title="SMRITI",version="0.2.0")

    def principal(authorization: str = Header(default="")):
        scheme,_,token=authorization.partition(" ")
        digest=hashlib.sha256(token.encode()).digest()
        for stored, scope in principals.items():
            if scheme.lower()=="bearer" and hmac.compare_digest(stored,digest):
                return scope
        raise HTTPException(401,"Valid bearer token required.")

    def owned(key, scope):
        row=store.get(scope[0],key)
        if row.agent!=scope[1]:
            raise MemoryNotFound("Memory is unavailable.")
        return row

    @app.exception_handler(ValueError)
    async def invalid(request,exc):
        return JSONResponse(status_code=400,content={"error":str(exc)})

    @app.exception_handler(ConflictError)
    async def conflict(request,exc):
        return JSONResponse(status_code=409,content={"error":str(exc)})

    @app.exception_handler(MemoryNotFound)
    async def missing(request,exc):
        return JSONResponse(status_code=404,content={"error":"Memory is unavailable."})

    @app.post("/v1/memories")
    def create(body:Ingest,scope=Depends(principal)):
        params=body.model_dump()
        key=params["idempotency_key"]
        if key:
            params["idempotency_key"]=hashlib.sha256((scope[1]+"\0"+key).encode()).hexdigest()
        return asdict(store.create(scope[0],agent=scope[1],**params))

    @app.get("/v1/memories/{key}")
    def get(key:str,scope=Depends(principal)):
        return asdict(owned(key,scope))

    @app.get("/v1/memories/{key}/history")
    def history(key:str,scope=Depends(principal)):
        owned(key,scope)
        return [asdict(r) for r in store.history(scope[0],key)]

    @app.patch("/v1/memories/{key}")
    def revise(key:str,body:Revision,scope=Depends(principal)):
        owned(key,scope)
        return asdict(store.update(scope[0],key,**body.model_dump()))

    @app.delete("/v1/memories/{key}",status_code=204)
    def delete(key:str,scope=Depends(principal)):
        if not store.delete(scope[0],key,agent=scope[1]):
            raise MemoryNotFound("Memory is unavailable.")
        return Response(status_code=204)

    @app.post("/v1/search")
    def search(body:Search,scope=Depends(principal)):
        rows=store.search(scope[0],agent=scope[1],**body.model_dump())
        return [{"score":score,"memory":asdict(row)} for score,row in rows]

    @app.post("/v1/facts")
    def facts(body:ClaimQuery,scope=Depends(principal)):
        return store.facts(scope[0],agent=scope[1],**body.model_dump())

    @app.post("/v1/context")
    def context(body:Search,scope=Depends(principal)):
        return store.context(scope[0],body.query,agent=scope[1],limit=body.limit,method=body.method,category=body.category)

    return app
