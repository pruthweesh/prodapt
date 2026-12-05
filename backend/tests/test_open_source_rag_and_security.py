"""Verification tests for Stage 4-11 open-source reuse, deep RAG isolation, CSRF guard, and skipped-agent API."""

from __future__ import annotations

from datetime import date
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from app.agents.base import build_agent_kb_tools
from app.agents.product_profiler.categories import resolve_category_profile
from app.models.agent_output import AgentExecutionStatus, AgentOutput
from app.models.knowledge_base import KnowledgeBase, KnowledgeBaseType
from app.models.knowledge_document import DocumentCategory
from app.models.pipeline_job import JobStatus, PipelineJob
from app.models.product import Product, ProductType
from app.services import knowledge_ingestion_service
from app.services.chunking_service import chunk_text
from app.services.evidence_assessment_service import EvidenceConfidence, assess_evidence
from app.services.knowledge_retrieval_service import RetrievalQuery, retrieve_knowledge
from tests.test_knowledge_retrieval_cp3 import _make_retrieved_chunk


def test_csrf_policy_blocks_cross_site_and_untrusted_cookie_mutations(anon_client: TestClient):
    reg = anon_client.post(
        "/api/auth/register",
        json={
            "email": "csrf-user@example.com",
            "full_name": "CSRF Check",
            "password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201

    # Cross-site Sec-Fetch-Site with auth cookie must be rejected 403
    blocked_sec_fetch = anon_client.post(
        "/api/products/",
        json={"name": "Blocked CSRF Product", "product_type": "HARD"},
        headers={"Sec-Fetch-Site": "cross-site"},
    )
    assert blocked_sec_fetch.status_code == 403

    # Untrusted Origin header with auth cookie must be rejected 403
    blocked_origin = anon_client.post(
        "/api/products/",
        json={"name": "Blocked Origin Product", "product_type": "HARD"},
        headers={"Origin": "https://evil-attacker.example"},
    )
    assert blocked_origin.status_code == 403

    # Allowed frontend origin works cleanly
    allowed_origin = anon_client.post(
        "/api/products/",
        json={"name": "Trusted Origin Product", "product_type": "HARD"},
        headers={"Origin": "http://localhost:5173"},
    )
    assert allowed_origin.status_code == 201


def test_langchain_recursive_splitter_and_bm25_ranking(db_session, tmp_path):
    long_text = (
        "Section 1: Consumer Habits.\n\n"
        + ("Millet snacks perform well in Bengaluru urban retail stores. " * 25)
        + "\n\nSection 2: Regulatory Labeling.\n\n"
        + ("FSSAI mandates allergen declarations and net weight formatting on front panels. " * 15)
    )
    chunks = chunk_text(long_text, chunk_size=400, chunk_overlap=60)
    assert len(chunks) >= 3
    assert all(c.metadata.get("splitter") == "langchain_recursive_character" for c in chunks)

    kb = KnowledgeBase(
        name=f"bm25-kb-{uuid4().hex[:6]}",
        display_name="BM25 Test KB",
        knowledge_type=KnowledgeBaseType.KB_A,
        is_active=True,
    )
    db_session.add(kb)
    db_session.commit()

    knowledge_ingestion_service.ingest_uploaded_document(
        db=db_session,
        knowledge_base_id=kb.id,
        filename="bm25_test.txt",
        content=long_text.encode("utf-8"),
        content_type="text/plain",
        title="Bengaluru Snacks & FSSAI Guide",
        category=DocumentCategory.REGULATIONS,
        state="Karnataka",
        country="India",
        storage_dir=tmp_path,
        embedding_provider_name="none",
    )

    res = retrieve_knowledge(
        db_session,
        RetrievalQuery(query="FSSAI allergen net weight", knowledge_base_id=kb.id, limit=5),
    )
    assert res.retrieval_mode == "lexical_bm25"
    assert len(res.results) >= 1
    assert "allergen" in res.results[0].content.lower()


def test_private_kb_strict_owner_isolation_across_search_agents_and_tools(
    client: TestClient,
    second_user_client: TestClient,
    db_session,
    tmp_path,
):
    # User 1 creates a private KB and ingests confidential intel
    kb1_resp = client.post(
        "/api/knowledge/bases",
        json={"display_name": "User 1 Secret Market Dossier", "knowledge_type": "KB_A"},
    )
    assert kb1_resp.status_code == 201
    kb1_id = UUID(kb1_resp.json()["id"])
    kb1_row = db_session.query(KnowledgeBase).filter(KnowledgeBase.id == kb1_id).one()

    knowledge_ingestion_service.ingest_uploaded_document(
        db=db_session,
        knowledge_base_id=kb1_id,
        filename="secret_delta9.txt",
        content=b"Confidential Launch Code Delta-9981 pricing strategy for Karnataka organic tea.",
        content_type="text/plain",
        title="Confidential Delta-9981",
        category=DocumentCategory.MARKET_CONDITIONS,
        state="Karnataka",
        country="India",
        storage_dir=tmp_path,
        embedding_provider_name="none",
    )

    # User 2 searches for the secret keyword -> MUST receive 0 results
    u2_search = second_user_client.post(
        "/api/knowledge/search",
        json={"query": "Delta-9981 Karnataka organic tea", "limit": 5},
    )
    assert u2_search.status_code == 200
    assert u2_search.json()["results"] == []

    # User 2 runs Product Profiler -> MUST NOT receive User 1 private chunks
    u2_prod = second_user_client.post(
        "/api/products/",
        json={
            "name": "Delta-9981 Tea",
            "product_type": "HARD",
            "category": "Beverages",
            "description": "Karnataka organic tea blend.",
        },
    ).json()
    u2_prof = second_user_client.post(
        "/api/agents/product-profiler/analyze",
        json={"product_id": u2_prod["id"]},
    )
    assert u2_prof.status_code == 200
    assert u2_prof.json()["evidence"]["kb_a_count"] == 0

    # User 1 searches & uses LangChain KB @tool -> retrieves private dossier cleanly
    u1_search = client.post(
        "/api/knowledge/search",
        json={"query": "Delta-9981 Karnataka organic tea", "limit": 5},
    )
    assert u1_search.status_code == 200
    assert len(u1_search.json()["results"]) == 1

    tools = build_agent_kb_tools(db_session, owner_id=kb1_row.owner_id)
    assert len(tools) == 2
    tool_hits = tools[0].invoke({"query": "Delta-9981", "state": "Karnataka"})
    assert len(tool_hits) == 1
    assert "Delta-9981" in tool_hits[0]["content"]


def test_evidence_confidence_enforces_url_and_recency_rules():
    today = date(2026, 12, 3)

    # Without source_url -> capped at LOW even when score is high
    no_url = _make_retrieved_chunk(
        content="Internal note without external URL.",
        final_score=0.80,
        publication_date=today,
    )
    # Override frozen dataclass via object.__setattr__ or rebuild cleanly
    from dataclasses import replace

    no_url = replace(no_url, source_url=None)
    assess_no_url = assess_evidence([no_url], reference_date=today)
    assert assess_no_url.confidence == EvidenceConfidence.LOW
    assert any("lack supporting external source urls" in l.lower() for l in assess_no_url.limitations)


def test_rapidfuzz_fuzzy_category_resolution():
    prof = resolve_category_profile("wool sweater knitwear apperal")
    assert prof.key == "clothing_and_fashion"


def test_skipped_agent_api_surfaces_skipped_status_not_failed_or_completed(
    client: TestClient,
    db_session,
):
    p_resp = client.post(
        "/api/products/",
        json={"name": "Skipped Check Item", "product_type": "HARD", "category": "Snacks"},
    )
    assert p_resp.status_code == 201
    prod_id = UUID(p_resp.json()["id"])
    prod = db_session.query(Product).filter(Product.id == prod_id).one()

    job = PipelineJob(product_id=prod.id, owner_id=prod.owner_id, status=JobStatus.FAILED)
    db_session.add(job)
    db_session.flush()

    row = AgentOutput(
        job_id=job.id,
        agent_name="cultural_analyst",
        status=AgentExecutionStatus.FAILED,
        output_data=None,
        rationale="Skipped because mandatory upstream agent 'location_recommender' failed.",
        error_message="Skipped because mandatory upstream agent 'location_recommender' failed.",
        execution_metadata={"skipped": True, "skip_reason": "upstream failed"},
    )
    db_session.add(row)
    db_session.commit()

    status_resp = client.get(f"/api/pipelines/{job.id}/status")
    assert status_resp.status_code == 200
    summary = status_resp.json()["agent_summary"]["cultural_analyst"]
    assert summary["status"] == "SKIPPED"
    assert summary["is_skipped"] is True

    results_resp = client.get(f"/api/pipelines/{job.id}/results")
    assert results_resp.status_code == 200
    agent_item = results_resp.json()["agents"][0]
    assert agent_item["status"] == "SKIPPED"
    assert agent_item["is_skipped"] is True
    assert agent_item["has_data"] is False
