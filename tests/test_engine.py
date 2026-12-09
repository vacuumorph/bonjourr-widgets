import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import engine  # noqa: E402
from engine import Engine, Region, Render, Widget  # noqa: E402


class Box(Widget):
    id, live = "box", 0.01

    def __init__(self):
        self.svgs = ['<svg width="10" height="10"></svg>'] * 3 + ['<svg width="20" height="20"></svg>']

    def render(self):
        svg = self.svgs.pop(0) if len(self.svgs) > 1 else self.svgs[0]
        return Render(svg, 10, 10, [Region(1, 2, 3, 4, "https://a.example"), Region(5, 6, 7, 8, "https://b.example")])


class EngineTest(unittest.TestCase):
    def test_css_places_one_slot_per_region(self):
        e = Engine([Box()])
        css = e.css()
        self.assertIn('href$="/slot/0"', css)
        self.assertIn('href$="/slot/1"', css)
        self.assertIn("position-anchor: --bw-box", css)
        self.assertEqual(e.slot(1), "https://b.example")
        self.assertIsNone(e.slot(2))

    def test_stream_sends_only_changes_and_pads_small_frames(self):
        out, w = io.BytesIO(), Box()
        e = Engine([w])
        engine.STREAM_MAX = 0.2
        e.stream("box", out)
        frames = out.getvalue().split(b"--frame\r\nContent-Type: image/svg+xml\r\n\r\n")[1:-1]
        self.assertEqual(len(frames), 2)
        self.assertTrue(all(len(f) >= engine.PAD for f in frames))


if __name__ == "__main__":
    unittest.main()
