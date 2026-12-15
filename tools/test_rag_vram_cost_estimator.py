import unittest

from tools.rag_vram_cost_estimator import estimate_rag_sizing, format_report


class TestRagVramCostEstimator(unittest.TestCase):
    def test_midsize_32b_with_vlm_ocr_exceeds_48gb_card(self) -> None:
        res = estimate_rag_sizing(corpus_gb=50, qps=3, ctx=16384, deploy="on_prem", model="32b", vlm_ocr=True)
        # (21.0 + 3*1.4*4*1.15 + 4.5 + 12.0) * 1.2 = (21 + 19.3 + 4.5 + 12) * 1.2 = 68.16 -> 69 GB
        self.assertGreater(res.total_vram_gb, 48)
        self.assertLessEqual(res.total_vram_gb, 96)
        self.assertIn("H20 96GB", res.recommended_gpu)
        self.assertIn("VLM Table Guardrail", " ".join(res.alerts))
        self.assertIn("https://space-bit.com/tools/rag-cost-estimator/", res.interactive_url_en)
        self.assertIn("ocr=vlm_ocr", res.interactive_url_en)

    def test_on_prem_api_triggers_conflict_alert(self) -> None:
        res = estimate_rag_sizing(corpus_gb=20, qps=3, ctx=16384, deploy="on_prem", model="api", vlm_ocr=False)
        self.assertTrue(any("Conflict Alert" in a for a in res.alerts))

    def test_high_qps_32k_triggers_kv_alert_and_report_contains_contact(self) -> None:
        res = estimate_rag_sizing(corpus_gb=100, qps=10, ctx=32768, deploy="vpc_cloud", model="32b", vlm_ocr=False)
        self.assertTrue(any("KV-Cache Alert" in a for a in res.alerts))
        txt = format_report(res)
        self.assertIn("zhangze1029@gmail.com", txt)
        self.assertIn("zzx_ing", txt)
        self.assertIn("#sb-contact", txt)


if __name__ == "__main__":
    unittest.main()
