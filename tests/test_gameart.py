from __future__ import annotations

import base64
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

import gameart
from providers import pixellab


class PathSafetyTests(unittest.TestCase):
    def test_rejects_reference_escape_for_staging_path(self):
        with self.assertRaises(ValueError):
            gameart.safe_under(gameart.STAGING / ".." / "References" / "x.png", gameart.STAGING)

    def test_rejects_final_escape(self):
        with self.assertRaises(ValueError):
            gameart.safe_under(gameart.FINAL / ".." / "References" / "x.png", gameart.FINAL)


class ValidationTests(unittest.TestCase):
    def test_validation_counts_partial_alpha_and_dimension_mismatch(self):
        with tempfile.TemporaryDirectory(dir=gameart.STAGING) as folder:
            image = Path(folder) / "sample.png"
            Image.new("RGBA", (2, 2), (10, 20, 30, 128)).save(image)
            result = gameart.validate(image, (3, 2))
            self.assertEqual(result["alpha"]["partial"], 4)
            self.assertFalse(result["checks"]["expected_dimensions"])
            self.assertTrue(result["checks"]["partial_alpha_present"])
            self.assertFalse(result["passed_technical_checks"])

    def test_empty_file_fails(self):
        with tempfile.TemporaryDirectory(dir=gameart.STAGING) as folder:
            image = Path(folder) / "empty.png"
            Image.new("RGBA", (2, 2), (0, 0, 0, 0)).save(image)
            self.assertFalse(gameart.validate(image)["passed_technical_checks"])

    def test_preview_slices_frames_without_resizing_source(self):
        with tempfile.TemporaryDirectory(dir=gameart.STAGING) as folder:
            source = Path(folder) / "strip.png"
            preview = Path(folder) / "preview.gif"
            image = Image.new("RGBA", (4, 2), (0, 0, 0, 0))
            image.putpixel((0, 0), (255, 0, 0, 255)); image.putpixel((2, 0), (0, 255, 0, 255)); image.save(source)
            gameart.slice_preview(source, (2, 2), preview, 75)
            with Image.open(preview) as result:
                self.assertEqual(result.n_frames, 2)
                self.assertEqual(result.size, (8, 8))
            report = gameart.validate(source, frame_size=(2, 2))
            self.assertEqual(report["frame_count"], 2)
            self.assertTrue(report["checks"]["frame_geometry_valid"])
            with Image.open(source) as original:
                self.assertEqual(original.size, (4, 2))


class PlanningTests(unittest.TestCase):
    def test_boss_animation_plan_does_not_include_unrelated_enemy_or_terrain(self):
        result = gameart.plan("forest boss animation")
        self.assertIn("Bog-bird_lift.png", result["selected_references"])
        self.assertIn("Maim_run_d.png", result["selected_references"])
        self.assertNotIn("Soldier_attack_r.png", result["selected_references"])
        self.assertNotIn("Forest Tileset.png", result["selected_references"])


class ApprovalTests(unittest.TestCase):
    def test_approval_never_overwrites(self):
        with tempfile.TemporaryDirectory(dir=gameart.STAGING) as stage, tempfile.TemporaryDirectory(dir=gameart.FINAL) as final:
            src = Path(stage) / "source.png"; dest = Path(final) / "approved.png"
            Image.new("RGBA", (1, 1), (255, 0, 0, 255)).save(src)
            dest.write_bytes(b"keep")
            with patch.object(gameart, "FINAL", Path(final)):
                with self.assertRaises(FileExistsError): gameart.approve(src, "approved.png")
            self.assertEqual(dest.read_bytes(), b"keep")


class ProviderTests(unittest.TestCase):
    def test_large_boss_strip_requires_and_accepts_exact_crop(self):
        path = gameart.REFERENCES / "Bog-bird_lift.png"
        with self.assertRaisesRegex(pixellab.PixelLabError, "--ref-box"):
            pixellab._b64_image(path)
        payload, dimensions = pixellab._b64_image(path, (0, 0, 192, 105))
        self.assertEqual(dimensions, (192, 105))
        self.assertTrue(payload["base64"].startswith("data:image/png;base64,"))

    def test_missing_token_does_not_create_output_or_call_provider(self):
        with tempfile.TemporaryDirectory(dir=gameart.STAGING) as folder:
            target = Path(folder) / "new-session"
            with patch.dict(os.environ, {}, clear=True):
                with self.assertRaisesRegex(pixellab.PixelLabError, "No provider request was made"):
                    pixellab.generate(prompt="test", size=(32, 32), references=[gameart.REFERENCES / "Bog-bird_lift.png"], out_dir=target)
            self.assertFalse(target.exists())

    def test_image_payload_decoder_accepts_data_url(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "one.png"; Image.new("RGBA", (1, 1), (1, 2, 3, 4)).save(path)
            payload = base64.b64encode(path.read_bytes()).decode()
            decoded = pixellab._extract_images({"images": [{"base64": "data:image/png;base64," + payload}]})
            self.assertEqual(decoded, [path.read_bytes()])

    def test_successful_provider_job_writes_raw_asset_and_provenance_only_to_staging(self):
        with tempfile.TemporaryDirectory(dir=gameart.STAGING) as folder:
            folder = Path(folder)
            ref = folder / "reference.png"; Image.new("RGBA", (16, 16), (9, 8, 7, 255)).save(ref)
            generated = folder / "generated.png"; Image.new("RGBA", (16, 16), (1, 2, 3, 255)).save(generated)
            payload = base64.b64encode(generated.read_bytes()).decode()
            responses = [
                {"background_job_id": "job-1", "status": "processing"},
                {"id": "job-1", "status": "completed", "last_response": {"images": [{"base64": payload}]}, "usage": {"usd": 0.01}},
            ]
            final_before = list(gameart.FINAL.iterdir())
            with patch.dict(os.environ, {"PIXELLAB_API_KEY": "test-token"}), patch.object(pixellab, "_json_request", side_effect=responses), patch.object(pixellab.time, "sleep"):
                outputs = pixellab.generate(prompt="test sprite", size=(16, 16), references=[ref], out_dir=folder / "session", seed=17)
            self.assertEqual(len(outputs), 1)
            self.assertTrue(outputs[0].is_file())
            record = json.loads((folder / "session" / "request.json").read_text())
            self.assertEqual(record["job_id"], "job-1")
            self.assertEqual(record["outputs"][0]["path"], outputs[0].name)
            self.assertEqual(list(gameart.FINAL.iterdir()), final_before)


if __name__ == "__main__":
    unittest.main()
