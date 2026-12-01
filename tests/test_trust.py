import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

INSTALLER = Path(__file__).resolve().parents[1] / "build_files/trust/install.py"


class TrustTest(unittest.TestCase):
    def test_strict_bootc_default_and_existing_transport_rules(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            policy = root / "etc/containers/policy.json"
            policy.parent.mkdir(parents=True)
            existing = [{"type": "insecureAcceptAnything"}]
            other = [{"type": "reject"}]
            policy.write_text(json.dumps({
                "default": existing,
                "transports": {"docker": {"quay.io/other": other}},
            }))
            key = root / "test.pub"
            key.write_text("test fixture")
            for _ in range(2):
                subprocess.run([sys.executable, INSTALLER, key, "--root", root], check=True)
            policy = json.loads(policy.read_text())
            self.assertEqual(policy["default"], [{"type": "reject"}])
            self.assertEqual(policy["transports"]["docker"][""], existing)
            self.assertEqual(policy["transports"]["docker"]["quay.io/other"], other)
            rule, = policy["transports"]["docker"]["ghcr.io/mikucupik/cupik-os"]
            self.assertEqual(rule["type"], "sigstoreSigned")
            self.assertEqual((root / rule["keyPath"].lstrip("/")).read_text(), key.read_text())
