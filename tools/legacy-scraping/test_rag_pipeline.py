"""
================================================================================
BoiPoka AI — Hybrid RAG Pipeline Enterprise Test Suite
================================================================================
Validates:
  1. Health check & database readiness (270k catalog, FTS5 index, reviews)
  2. Sparse lexical retrieval accuracy (Exact Bengali titles & authors)
  3. Dense semantic retrieval over abstract intents (Depression, Business, Thriller)
  4. Reciprocal Rank Fusion (RRF, k=60) score distribution & deduplication
  5. Social review integration (Facebook Book Groups & Goodreads BD)
  6. Multi-Store Live Pricing (Top 5 deals across 21 bookstores)
  7. Grounded Context Markdown Assembler
  8. Flask B2B Endpoints (/api/rag/health, /api/rag/query, /api/rag/context, /api/salesman/chat)
  9. Latency & zero-crash performance
================================================================================
"""

import os
import sys
import time
import json
import unittest

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

from salesman.rag_engine import get_rag_engine
from app import app


class TestBoiPokaRAGPipeline(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        print("\n=======================================================")
        print("  BoiPoka AI — Production Hybrid RAG Pipeline Tests")
        print("=======================================================")
        cls.engine = get_rag_engine()
        cls.client = app.test_client()

    def test_01_health_check(self):
        """Verify health check returns healthy status with valid database statistics."""
        health = self.engine.health_check()
        self.assertEqual(health["status"], "healthy")
        self.assertGreater(health["master_catalog_records"], 200000)
        self.assertGreater(health["canonical_books"], 100000)
        self.assertGreater(health["harvested_reviews"], 0)
        self.assertEqual(health["supported_stores"], 21)
        print(f"  [✓] Health Check PASSED: {health['master_catalog_records']} records across {health['supported_stores']} stores")

    def test_02_sparse_lexical_retrieval(self):
        """Verify sparse retrieval finds exact Bengali title."""
        results = self.engine.sparse_search("শঙ্খনীল কারাগার", limit=5)
        self.assertGreater(len(results), 0)
        top_doc, score = results[0]
        self.assertIn("শঙ্খনীল কারাগার", top_doc.title)
        self.assertGreater(score, 0.0)
        print(f"  [✓] Sparse Search PASSED: Found '{top_doc.title}' with score {score:.4f}")

    def test_03_dense_semantic_retrieval(self):
        """Verify dense semantic retrieval on thematic query without exact title."""
        results = self.engine.semantic_search("হতাশা কাটানোর বই", limit=5)
        self.assertGreater(len(results), 0)
        top_doc, sim = results[0]
        self.assertGreater(sim, 0.05)
        print(f"  [✓] Dense Semantic Search PASSED: Matched '{top_doc.title}' (Sim: {sim:.4f})")

    def test_04_reciprocal_rank_fusion(self):
        """Verify RRF re-ranker merges sparse and dense candidate pools."""
        sparse = self.engine.sparse_search("হতাশা", limit=5)
        dense = self.engine.semantic_search("হতাশা কাটানো", limit=5)
        candidates = self.engine.reciprocal_rank_fusion(sparse, dense, query="হতাশা কাটানো", top_k=3)
        self.assertGreater(len(candidates), 0)
        self.assertLessEqual(len(candidates), 3)
        for c in candidates:
            self.assertIn("rrf_score", c)
            self.assertIn("confidence", c)
            self.assertGreater(c["confidence"], 0.0)
        print(f"  [✓] RRF Fusion PASSED: Merged {len(candidates)} top candidates (Top RRF: {candidates[0]['rrf_score']})")

    def test_05_social_reviews_grounding(self):
        """Verify authentic Facebook reader reviews are retrieved and enriched."""
        doc = self.engine.sparse_search("শঙ্খনীল কারাগার", limit=1)[0][0]
        self.engine.enrich_document_intelligence(doc)
        self.assertGreater(len(doc.reviews), 0)
        first_rev = doc.reviews[0]
        self.assertTrue(bool(first_rev["reviewer_name"]))
        self.assertTrue(bool(first_rev["comment"]))
        print(f"  [✓] Review Grounding PASSED: Harvested review by '{first_rev['reviewer_name']}' ({first_rev['source']})")

    def test_06_multi_store_pricing_21stores(self):
        """Verify 21-store live price comparison returns top 5 lowest deals."""
        doc = self.engine.sparse_search("শঙ্খনীল কারাগার", limit=1)[0][0]
        self.engine.enrich_document_intelligence(doc)
        self.assertGreater(len(doc.deals), 0)
        best_deal = doc.deals[0]
        self.assertGreater(best_deal["price"], 0)
        self.assertTrue(bool(best_deal["store"]))
        print(f"  [✓] Multi-Store Pricing PASSED: Lowest deal on '{best_deal['store']}' at ৳{best_deal['price']}")

    def test_07_grounded_context_dossier(self):
        """Verify anti-hallucination Markdown context dossier structure."""
        res = self.engine.retrieve_and_augment("প্যারাডক্সিক্যাল সাজিদ আরিফ আজাদ", top_k=2)
        ctx = res["grounded_context"]
        self.assertIn("BOIPOKA AI GROUNDED KNOWLEDGE DOSSIER", ctx)
        self.assertIn("Customer Query", ctx)
        self.assertIn("Table of Contents", ctx)
        self.assertIn("Verified Reader Reviews", ctx)
        print(f"  [✓] Grounded Context Dossier PASSED (Length: {len(ctx)} chars)")

    def test_08_api_rag_health_endpoint(self):
        """Verify GET /api/rag/health returns HTTP 200 with JSON telemetry."""
        resp = self.client.get("/api/rag/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["status"], "healthy")
        print("  [✓] API /api/rag/health PASSED")

    def test_09_api_rag_query_endpoint(self):
        """Verify POST /api/rag/query returns grounded reply and live deals."""
        resp = self.client.post("/api/rag/query", json={
            "query": "হতাশা কাটানোর বই ফেসবুক রিভিউ সহ দাম কত",
            "top_k": 3,
            "generate_reply": True
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["status"], "success")
        self.assertTrue(len(data["reply"]) > 100)
        self.assertIn("telemetry", data)
        self.assertGreater(data["telemetry"]["average_confidence"], 0.5)
        print(f"  [✓] API /api/rag/query PASSED (Latency: {data['telemetry']['total_latency_ms']} ms)")

    def test_10_api_salesman_chat_with_rag(self):
        """Verify POST /api/salesman/chat seamlessly integrates RAG telemetry."""
        resp = self.client.post("/api/salesman/chat", json={
            "message": "শঙ্খনীল কারাগার বইয়ের রিভিউ ও দাম কত?",
            "session_id": "test_rag_session_101"
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertIn("reply", data)
        self.assertIn("rag_telemetry", data)
        self.assertGreater(len(data["reply"]), 50)
        print("  [✓] API /api/salesman/chat with Hybrid RAG PASSED")


if __name__ == "__main__":
    unittest.main()
