"""Add trust for CUPIK's repository without changing the base image's policies."""
import json
from pathlib import Path
import shutil
import sys

KEY_PATH = "/usr/share/cupik/trust/cosign.pub"
IMAGE = "ghcr.io/mikucupik/cupik-os"

source = Path(sys.argv[1])
key = Path(KEY_PATH)
key.parent.mkdir(parents=True, exist_ok=True)
shutil.copyfile(source, key)
key.chmod(0o644)
config = Path("/etc/containers")
policy = config / "policy.json"
data = json.loads(policy.read_text())
data.setdefault("transports", {}).setdefault("docker", {})[IMAGE] = [{
    "type": "sigstoreSigned",
    "keyPath": KEY_PATH,
    "signedIdentity": {"type": "matchRepository"},
}]
policy.write_text(json.dumps(data, indent=2) + "\n")
registries = config / "registries.d"
registries.mkdir(exist_ok=True)
(registries / "cupik.yaml").write_text(f"docker:\n  {IMAGE}:\n    use-sigstore-attachments: true\n")
