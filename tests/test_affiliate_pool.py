from __future__ import annotations

import copy
import json
import os
import sys
import unittest
from typing import Any, Dict, List

from PIL import Image

WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if WORKSPACE_DIR not in sys.path:
    sys.path.insert(0, WORKSPACE_DIR)

from tools.build_affiliate_catalog import validate_catalog
from tools.fetch_affiliate_images import validate_studio_image
from tools.maintain_affiliate_pool import clean_pool, enrich_from_news


class TestAffiliatePoolMaintenance(unittest.TestCase):
    def test_validate_studio_image_rejects_black_box_and_checkerboard(self) -> None:
        black = Image.new("RGB", (240, 240), (0, 0, 0))
        ok_black, reason_black = validate_studio_image(black, is_book=False)
        self.assertFalse(ok_black)
        self.assertIn("uniform_blank", reason_black)

        # Black border with bright center box -> dark_border rejection
        black_box = Image.new("RGB", (240, 240), (5, 5, 5))
        for y in range(40, 200):
            for x in range(40, 200):
                black_box.putpixel((x, y), (220, 220, 220))
        ok_box, reason_box = validate_studio_image(black_box, is_book=False)
        self.assertFalse(ok_box)
        self.assertTrue(reason_box.startswith("dark_border"))

        # Baked transparency checkerboard corner
        chk = Image.new("RGB", (240, 240), (255, 255, 255))
        for y in range(240):
            for x in range(240):
                if ((x // 8) + (y // 8)) % 2 == 0:
                    chk.putpixel((x, y), (204, 204, 204))
        for y in range(70, 170):
            for x in range(70, 170):
                chk.putpixel((x, y), (40, 90, 180))
        ok_chk, reason_chk = validate_studio_image(chk, is_book=False)
        self.assertFalse(ok_chk)
        self.assertEqual(reason_chk, "baked_checkerboard")

    def test_clean_pool_removes_blocklisted_and_deduplicates_tags(self) -> None:
        sample: List[Dict[str, Any]] = [
            {
                "id": "hw-flipper-zero",
                "category": "edge",
                "accent": "indigo",
                "url": "https://www.amazon.com/s?k=Flipper+Zero&tag=purrpulse-20",
                "tags": ["flipper", "rf", "gpio", "security"],
                "image": "/images/products/hw-flipper-zero.webp",
                "en": {"badge": "X", "name": "Flipper Zero", "tagline": "t", "cta": "c", "hint": "h"},
                "zh": {"badge": "X", "name": "Flipper Zero", "tagline": "t", "cta": "c", "hint": "h"},
            },
            {
                "id": "ai-airpods-pro-3",
                "category": "earbuds",
                "accent": "indigo",
                "url": "https://www.amazon.com/s?k=Apple+AirPods+Pro+3&tag=purrpulse-20",
                "tags": ["apple", "anc", "APPLE", "live translation", "earbuds"],
                "image": "/images/products/ai-airpods-pro-3.webp",
                "en": {"badge": "X", "name": "Apple AirPods Pro 3", "tagline": "t", "cta": "c", "hint": "h"},
                "zh": {"badge": "X", "name": "AirPods Pro 3", "tagline": "t", "cta": "c", "hint": "h"},
            },
        ]
        lifecycle: Dict[str, Any] = {
            "blocked_ids": ["hw-flipper-zero"],
            "blocked_keywords": ["flipper zero"],
            "retired_history": [],
        }
        cleaned, res = clean_pool(copy.deepcopy(sample), lifecycle, repair_images=False, prune_orphans=False)
        self.assertEqual([x["id"] for x in cleaned], ["ai-airpods-pro-3"])
        self.assertEqual(len(res["removed"]), 1)
        self.assertEqual(cleaned[0]["tags"], ["apple", "anc", "live translation", "earbuds"])

    def test_news_tag_enrichment_is_domain_isolated(self) -> None:
        sample: List[Dict[str, Any]] = [
            {
                "id": "hw-yubikey-bio",
                "category": "gear",
                "accent": "rose",
                "url": "https://www.amazon.com/s?k=YubiKey+Bio&tag=purrpulse-20",
                "tags": ["yubikey", "fido2", "security", "hardware key"],
                "image": "/images/products/hw-yubikey-bio.webp",
            },
            {
                "id": "edge-roborock-saros-10r",
                "category": "edge",
                "accent": "sky",
                "url": "https://www.amazon.com/s?k=Roborock+Saros+10R&tag=purrpulse-20",
                "tags": ["roborock", "lidar", "robot vacuum", "matter"],
                "image": "/images/products/edge-roborock-saros-10r.webp",
            },
        ]
        news_payload = {
            "grouped": {
                "news": [
                    {"title_en": "Startup raises $150M to defend AI agents from phishing and zero-day attacks", "summary_en": "Passkey enforcement."}
                ]
            }
        }
        updated, enr = enrich_from_news(sample, {"blocked_ids": [], "blocked_keywords": []}, news_payload, discover=False)
        self.assertGreaterEqual(enr["tag_updates"], 1)
        self.assertIn("phishing", updated[0]["tags"])
        self.assertNotIn("phishing", updated[1]["tags"])

    def test_live_catalog_passes_strict_validation(self) -> None:
        cat_path = os.path.join(WORKSPACE_DIR, "data", "affiliate_products.json")
        if os.path.exists(cat_path):
            with open(cat_path, "r", encoding="utf-8") as f:
                items = json.load(f)
            validate_catalog(items)


if __name__ == "__main__":
    unittest.main()
