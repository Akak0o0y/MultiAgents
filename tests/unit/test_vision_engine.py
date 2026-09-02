"""Unit tests for Multimodal Agentic Vision Engine."""

import pytest
from pathlib import Path
from cagent.sandbox.vision_engine import VisionEngine


def test_vision_bounding_boxes():
    """Verify VisionEngine converts UI element metadata into pixel bounding boxes."""
    engine = VisionEngine()
    elements = [
        {"id": "btn_dispatch", "tag": "button", "text": "Dispatch", "x": 100, "y": 200, "width": 150, "height": 40},
        {"id": "input_query", "tag": "input", "text": "Search...", "x": 100, "y": 260, "width": 300, "height": 35},
    ]

    boxes = engine.extract_bounding_boxes_from_dom(elements)
    assert len(boxes) == 2
    assert boxes[0].center_x == 175.0  # 100 + 150/2
    assert boxes[0].center_y == 220.0  # 200 + 40/2
    assert boxes[1].center_x == 250.0  # 100 + 300/2


def test_vision_diff_comparison(tmp_path: Path):
    """Verify visual diff comparator evaluates image files."""
    img_a = tmp_path / "img_a.png"
    img_b = tmp_path / "img_b.png"

    img_a.write_bytes(b"dummy_png_content_version_1")
    img_b.write_bytes(b"dummy_png_content_version_1_modified")

    engine = VisionEngine()
    diff_res = engine.compare_visual_diff(str(img_a), str(img_b))

    assert "similarity_score" in diff_res
    assert diff_res["similarity_score"] > 0.5
    assert diff_res["visual_pass"] is True
