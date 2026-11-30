"""Cover both DLI input methods and invalid calculation inputs."""

import math
from pathlib import Path
import sys
import unittest

GUI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(GUI))

from daily_light_integral import daily_light_integral, estimate_ppfd


class DailyLightIntegralTests(unittest.TestCase):
    def test_measured_ppfd_and_runtime(self):
        self.assertAlmostEqual(daily_light_integral("200", "16"), 11.52)
        self.assertAlmostEqual(daily_light_integral(200, 24), 17.28)
        self.assertEqual(daily_light_integral(200, 0), 0)
        self.assertEqual(daily_light_integral(0, 16), 0)

    def test_power_estimate_uses_efficacy_height_and_full_beam_angle(self):
        ppfd = estimate_ppfd(30, 1.5, 50, 90)
        self.assertAlmostEqual(ppfd, 45 / (math.pi * 0.5 ** 2))
        self.assertAlmostEqual(estimate_ppfd(30, 1.5, 100, 90), ppfd / 4)
        self.assertAlmostEqual(estimate_ppfd(30, 1.5, 50, 120), ppfd / 3)
        self.assertAlmostEqual(estimate_ppfd(30, 3, 50, 90), ppfd * 2)
        self.assertAlmostEqual(daily_light_integral(ppfd, 16), 3.30, places=2)
        self.assertEqual(estimate_ppfd(0, 1.5, 50, 90), 0)

    def test_invalid_values_identify_the_input(self):
        cases = (
            (daily_light_integral, (-1, 16), "PPFD"),
            (daily_light_integral, ("nan", 16), "PPFD"),
            (daily_light_integral, (200, 25), "Hours per day"),
            (daily_light_integral, (200, ""), "hours per day"),
            (estimate_ppfd, (-30, 1.5, 50, 90), "Lamp watts"),
            (estimate_ppfd, (30, 0, 50, 90), "Photon efficacy"),
            (estimate_ppfd, (30, 1.5, 0, 90), "Lamp height"),
            (estimate_ppfd, (30, 1.5, 50, 180), "Beam angle"),
            (estimate_ppfd, (30, 1.5, 50, 0), "Beam angle"),
        )
        for calculate, arguments, field in cases:
            with self.subTest(arguments=arguments):
                with self.assertRaisesRegex(ValueError, field):
                    calculate(*arguments)

    def test_extreme_values_are_handled(self):
        self.assertTrue(math.isfinite(daily_light_integral(1e308, 24)))
        self.assertGreater(daily_light_integral(1e308, 5e-324), 0)
        with self.assertRaisesRegex(ValueError, "footprint"):
            estimate_ppfd(30, 1.5, 1e-300, 90)
        with self.assertRaisesRegex(ValueError, "supported range"):
            estimate_ppfd(1e308, 3, 50, 90)


if __name__ == "__main__":
    unittest.main()
