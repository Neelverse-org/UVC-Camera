"""Dry-run-first descriptor plan for an already configured USB gadget."""
from __future__ import annotations

import argparse
from pathlib import Path

from src.uvc_identity import apply_write_plan, build_write_plan, load_identity


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--identity", type=Path, required=True)
    parser.add_argument("--gadget", type=Path, required=True)
    parser.add_argument("--profile", choices=("camera-only", "uvc-uac2-mic"),
                        default="camera-only")
    parser.add_argument("--apply", action="store_true", help="write planned descriptors")
    args = parser.parse_args()
    try:
        plan = build_write_plan(args.gadget, load_identity(args.identity), profile=args.profile)
        for path, value in plan.items():
            print(f"{path}: {value}")
        if args.apply:
            apply_write_plan(plan)
    except (OSError, ValueError, RuntimeError) as ex:
        parser.error(str(ex))


if __name__ == "__main__":
    main()
