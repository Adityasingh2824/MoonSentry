"""Build a deterministic source release and record OCI metadata when actually built."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from zipfile import ZipFile, ZipInfo, ZIP_STORED

RELEASE = "testing-0.6.0"
PATTERNS = ("requirements.lock", "packages/**/*.py", "packages/contracts/*.json", "services/**/*.py",
            "services/api/operator/*", "db/manage.py", "db/migrations/**/*.py", "fixtures/demo-*.json",
            "fixtures/hosted-smoke.json", "moonsentry-assets/MoonSentry-Final.png", "infra/hosted*",
            ".github/workflows/*.yml", "playwright.hosted.ts", "tests/hosted/*")


def digest(value):
    return "sha256:" + sha256(value).hexdigest()


def build(output, manifest, metadata=None, proof=None):
    files = sorted({f for pattern in PATTERNS for f in Path.cwd().glob(pattern) if f.is_file()})
    output.parent.mkdir(parents=True, exist_ok=True)
    hashes = {}
    with ZipFile(output, "w", compression=ZIP_STORED) as archive:
        for path in files:
            entry = path.relative_to(Path.cwd()).as_posix()
            data = path.read_bytes()
            if path.suffix != ".png":
                data = data.replace(b"\r\n", b"\n")
            item = ZipInfo(entry, (1980, 1, 1, 0, 0, 0))
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            archive.writestr(item, data)
            hashes[entry] = digest(data)
    image = None
    if metadata is not None:
        image = json.loads(metadata.read_bytes())["containerimage.digest"]
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", image):
            raise ValueError("Invalid OCI manifest digest")
    measured = json.loads(proof.read_bytes()) if proof else {}
    values = dict(release=RELEASE, base_commit="899e57a624f7e795058f26a8582506013c785383", schema="0003_hosted",
                  source_sha256=digest(output.read_bytes()), files=hashes, image_digest=image,
                  image_status="built" if image else "pending_container_engine", partner_acceptance="pending",
                  production="hold", live_protection=False, billing=False,
                  local_restore_seconds=measured.get("restore_seconds"),
                  local_configuration_window_seconds=measured.get("configuration_window_seconds"))
    manifest.write_text(json.dumps(values, indent=2)+"\n", encoding="utf8")
    print(values["source_sha256"])


if __name__ == "__main__":
    cmd = argparse.ArgumentParser()
    cmd.add_argument("--archive", required=True, type=Path)
    cmd.add_argument("--manifest", required=True, type=Path)
    cmd.add_argument("--metadata", type=Path)
    cmd.add_argument("--proof", type=Path)
    opts = cmd.parse_args()
    build(opts.archive, opts.manifest, opts.metadata, opts.proof)
