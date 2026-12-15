import unittest

from tools.mmwave_vs_vision_bom_selector import format_report, select_mmwave_architecture


class TestMmwaveVsVisionBomSelector(unittest.TestCase):
    def test_study_lamp_selects_60ghz_zero_camera(self) -> None:
        res = select_mmwave_architecture(scene="study_lamp", privacy="zero_optical", volume="10k", depth="posture_zone")
        self.assertIn("60GHz", res.recommended_arch)
        self.assertEqual(res.bom_60ghz_usd, "$3.20-$7.80")
        self.assertAlmostEqual(res.radome_half_wave_m1_mm, 1.49, places=1)
        self.assertAlmostEqual(res.range_resolution_cm, 3.0, places=1)
        self.assertIn("https://space-bit.com/tools/mmwave-vs-vision-selector/", res.interactive_url_en)
        self.assertIn("scene=study_lamp", res.interactive_url_en)

    def test_open_commercial_allows_comparison_with_edge_cam(self) -> None:
        res = select_mmwave_architecture(scene="office_space", privacy="standard", volume="1k", depth="posture_zone")
        self.assertIn("Edge AI NPU Camera", res.recommended_arch)
        self.assertIn("Edge Cam", res.recommended_bom_usd)

    def test_report_contains_48h_audit_contact_and_certs(self) -> None:
        res = select_mmwave_architecture(scene="smart_bath", privacy="zero_optical", volume="100k", depth="presence_motion")
        txt = format_report(res)
        self.assertIn("SRRC", txt)
        self.assertIn("FCC Part 15.255", txt)
        self.assertIn("zhangze1029@gmail.com", txt)
        self.assertIn("zzx_ing", txt)


if __name__ == "__main__":
    unittest.main()
