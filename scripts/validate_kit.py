"""Static checks for the public identity and USB-profile reference kit."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.uvc_identity import load_identity


def validate(root: Path, allow_placeholders: bool = False,
             registry: Path | None = None) -> list[str]:
    errors: list[str] = []
    try:
        test = load_identity(root / "identity/private-test.json")
        if not test.test_only or (test.vid, test.pid) != (0x1209, 0x0001):
            errors.append("private test identity must use 1209:0001")
        # Production example is intentionally gated until allocation scope is updated.
        production = root / "identity/requested-production.json"
        if '"allocation_confirmed": false' not in production.read_text(encoding="utf-8"):
            errors.append("production example must remain unconfirmed until registry review")
        camera = (root / "appliance/camera-only-override.yaml").read_text(encoding="utf-8")
        if "audio:\n      enabled: false" not in camera:
            errors.append("camera-only reference must disable audio")
        if not allow_placeholders and "https://example.com" in (root / "README.md").read_text(encoding="utf-8"):
            errors.append("placeholder URL in README")
        if registry is not None and (registry / "1209/4E56").exists():
            errors.append("1209:4E56 already exists in supplied registry checkout; review allocation scope")
    except (OSError, ValueError) as ex:
        errors.append(str(ex))
    return errors


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-placeholders", action="store_true")
    parser.add_argument("--registry", type=Path)
    args = parser.parse_args()
    for error in validate(Path(__file__).resolve().parents[1], args.allow_placeholders, args.registry):
        parser.exit(1, f"{error}\n")
    print("public kit checks passed")


if __name__ == "__main__":
    main()
