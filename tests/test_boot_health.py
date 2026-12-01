import importlib.machinery
import importlib.util
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

OS = Path(__file__).resolve().parents[1] / "os"
sys.path.insert(0, str(OS))
loader = importlib.machinery.SourceFileLoader("health", str(OS / "cupik-boot-health"))
spec = importlib.util.spec_from_loader(loader.name, loader)
health = importlib.util.module_from_spec(spec)
loader.exec_module(health)


class WifiTest(unittest.TestCase):
    def test_missing_reference_is_unchecked(self):
        for profiles in (None, "", "uuid:ethernet:eth0"):
            with patch.object(health, "run", return_value=profiles):
                self.assertEqual(health.wifi_check(), {"status": "unchecked"})

    def test_saved_network_without_association(self):
        with patch.object(health, "run", side_effect=["uuid:wifi:", "infrastructure"]):
            self.assertEqual(health.wifi_check(), {"status": "no_network"})

    def test_connection_reports_wifi_instead_of_ethernet(self):
        cases = ((4, 1, "online"), (3, 0, "no_internet"), (2, 1, "portal"),
                 (0, 1, "unchecked"), (1, 1, "no_internet"))
        for ipv4, ipv6, expected in cases:
            outputs = ["uuid:wifi:wlp1s0", "infrastructure", "full",
                       "/org/freedesktop/NetworkManager/Devices/1", f"u {ipv4}", f"u {ipv6}"]
            with self.subTest(ipv4=ipv4, ipv6=ipv6), patch.object(health, "run", side_effect=outputs):
                self.assertEqual(health.wifi_check(), {"status": expected})


class AudioTest(unittest.TestCase):
    def test_missing_pulse_response_is_unchecked(self):
        with patch.object(health, "run", return_value=None):
            self.assertEqual(health.sound_check(), {"status": "unchecked"})

    def test_virtual_dummy_is_not_output(self):
        with patch.object(health, "run", side_effect=["auto_null", '[{"name":"auto_null"}]']):
            self.assertEqual(health.sound_check(), {"status": "no_output"})

    def test_playback_is_tested_on_default_sink(self):
        sink = {"name": "speakers", "mute": False, "volume": {"mono": {"value": 50000}}}
        for played, expected in ((True, "sample_played"), (False, "playback_failed")):
            with patch.object(health, "run", side_effect=["speakers", json.dumps([sink])]), \
                    patch.object(health, "play_tone", return_value=played) as play:
                self.assertEqual(health.sound_check(), {"status": expected})
                play.assert_called_once_with("speakers")
