"""Add trust for CUPIK's signed OCI repository."""
import argparse
import json
from pathlib import Path
import shutil

KEY_PATH = "/usr/share/cupik/trust/cosign.pub"
IMAGE = "ghcr.io/mikucupik/cupik-os"


def install(source, root):
    key = root / KEY_PATH.lstrip("/")
    key.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, key)
    key.chmod(0o644)
    config = root / "etc/containers"
    policy = config / "policy.json"
    data = json.loads(policy.read_text())
    transports = data.setdefault("transports", {})
    original = data["default"]
    if any(item["type"] == "insecureAcceptAnything" for item in original):
        # bootc refuses a globally insecure default even with a repository
        # rule. Preserve fallback behavior for container and archive tools.
        for transport in ("docker", "containers-storage", "docker-archive",
                          "docker-daemon", "oci", "oci-archive", "dir"):
            transports.setdefault(transport, {}).setdefault("", original)
        data["default"] = [{"type": "reject"}]
    transports.setdefault("docker", {})[IMAGE] = [{
        "type": "sigstoreSigned",
        "keyPath": KEY_PATH,
        "signedIdentity": {"type": "matchRepository"},
    }]
    policy.write_text(json.dumps(data, indent=2) + "\n")
    registries = config / "registries.d"
    registries.mkdir(exist_ok=True)
    (registries / "cupik.yaml").write_text(f"docker:\n  {IMAGE}:\n    use-sigstore-attachments: true\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("key", type=Path)
    parser.add_argument("--root", type=Path, default=Path("/"))
    args = parser.parse_args()
    install(args.key, args.root)
