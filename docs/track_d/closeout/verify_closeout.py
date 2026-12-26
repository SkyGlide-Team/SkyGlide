"""Verify the published closeout files, accepting CRLF versus LF only."""
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EXPECTED = {
    "CHECKLIST_AR.md",
    "README.md",
    "evidence/closeout_verification.json",
    "evidence/explorer_software.json",
    "evidence/freeze_verification.json",
    "evidence/voice_software.json",
    "evidence/release_status_2026-12-27.json",
    "verify_closeout.py",
}


def main():
    entries = {}
    for line in (ROOT / "SHA256SUMS.txt").read_text(encoding="ascii").splitlines():
        digest, sep, name = line.partition("  ")
        if not sep or not re.fullmatch(r"[0-9a-f]{64}", digest) or name not in EXPECTED or name in entries:
            raise SystemExit("Invalid checksum entry")
        entries[name] = digest
    if set(entries) != EXPECTED:
        raise SystemExit("Missing checksum entries")
    for name, expected in sorted(entries.items()):
        path = ROOT / name
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(ROOT):
            raise SystemExit(f"Missing/unsafe file: {name}")
        actual = hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        if actual != expected:
            raise SystemExit(f"Checksum mismatch: {name}")
        print(f"PASS {name}")
    print(f"PASS {len(entries)}/{len(EXPECTED)} closeout checksums (LF-normalized)")


if __name__ == "__main__":
    main()
