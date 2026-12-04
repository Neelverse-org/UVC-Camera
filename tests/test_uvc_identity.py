from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from src.uvc_identity import Identity, apply_write_plan, build_write_plan, load_identity


class IdentityTests(unittest.TestCase):
    def test_private_test_identity_is_1209_0001(self) -> None:
        identity = Identity.private_test()
        self.assertEqual(identity.vid, 0x1209)
        self.assertEqual(identity.pid, 0x0001)
        self.assertTrue(identity.test_only)
        self.assertEqual(identity.manufacturer, "Neelverse Studios Private Limited")
        self.assertEqual(identity.product, "Neelverse UVC Camera")

    def test_requested_pid_requires_confirmed_allocation(self) -> None:
        with self.assertRaisesRegex(ValueError, "allocation has not been confirmed"):
            Identity(
                vid=0x1209,
                pid=0x4E56,
                manufacturer="Neelverse Studios Private Limited",
                product="Neelverse UVC Camera",
                serial="NVS-UVC-000001",
                test_only=False,
                allocation_confirmed=False,
            ).validate()

    def test_requested_pid_is_valid_after_confirmed_allocation(self) -> None:
        identity = Identity(
            vid=0x1209,
            pid=0x4E56,
            manufacturer="Neelverse Studios Private Limited",
            product="Neelverse UVC Camera",
            serial="NVS-UVC-000001",
            test_only=False,
            allocation_confirmed=True,
        )
        identity.validate()

    def test_serial_must_be_unique_style_ascii(self) -> None:
        identity = Identity.private_test()
        identity.serial = "short"
        with self.assertRaisesRegex(ValueError, "serial"):
            identity.validate()

    def test_load_identity_rejects_extra_fields(self) -> None:
        data = {
            "vid": "0x1209",
            "pid": "0x0001",
            "manufacturer": "Neelverse Studios Private Limited",
            "product": "Neelverse UVC Camera",
            "serial": "NVS-UVC-000001",
            "test_only": True,
            "allocation_confirmed": False,
            "hid": True,
        }
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp, "identity.json")
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "unsupported fields"):
                load_identity(path)


class ConfigfsPlanTests(unittest.TestCase):
    def make_gadget(self, root: Path) -> Path:
        gadget = root / "g1"
        (gadget / "strings" / "0x409").mkdir(parents=True)
        (gadget / "functions" / "uvc.usb0").mkdir(parents=True)
        for relative, value in {
            "UDC": "",
            "idVendor": "0x1d6b",
            "idProduct": "0x0104",
            "bcdDevice": "0x0100",
            "strings/0x409/manufacturer": "old",
            "strings/0x409/product": "old",
            "strings/0x409/serialnumber": "old",
        }.items():
            (gadget / relative).write_text(value, encoding="ascii")
        return gadget

    def test_write_plan_contains_only_identity_descriptors(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            gadget = self.make_gadget(Path(temp))
            plan = build_write_plan(gadget, Identity.private_test())
            self.assertEqual(
                set(plan),
                {
                    gadget / "idVendor",
                    gadget / "idProduct",
                    gadget / "bcdDevice",
                    gadget / "strings/0x409/manufacturer",
                    gadget / "strings/0x409/product",
                    gadget / "strings/0x409/serialnumber",
                },
            )
            self.assertEqual(plan[gadget / "idVendor"], "0x1209")
            self.assertEqual(plan[gadget / "idProduct"], "0x0001")

    def test_bound_gadget_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            gadget = self.make_gadget(Path(temp))
            (gadget / "UDC").write_text("fe980000.usb", encoding="ascii")
            with self.assertRaisesRegex(RuntimeError, "must be unbound"):
                build_write_plan(gadget, Identity.private_test())

    def test_non_uvc_functions_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            gadget = self.make_gadget(Path(temp))
            (gadget / "functions" / "hid.usb0").mkdir()
            with self.assertRaisesRegex(RuntimeError, "non-UVC USB functions"):
                build_write_plan(gadget, Identity.private_test())

    def test_production_composite_needs_separate_scope_confirmation(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            gadget = self.make_gadget(Path(temp))
            audio = gadget / "functions" / "uac2.usb0"
            audio.mkdir()
            (audio / "c_chmask").write_text("1", encoding="ascii")
            (audio / "p_chmask").write_text("0", encoding="ascii")
            config = gadget / "configs" / "c.1"
            config.mkdir(parents=True)
            for name in ("uvc.usb0", "uac2.usb0"):
                (config / name).symlink_to(gadget / "functions" / name)
            identity = Identity(0x1209, 0x4E56, "Neelverse Studios Private Limited",
                                "Neelverse UVC Camera", "NVS-UVC-000001", False, True)
            with self.assertRaisesRegex(ValueError, "composite.*scope"):
                build_write_plan(gadget, identity, profile="uvc-uac2-mic")
            identity.composite_scope_confirmed = True
            self.assertEqual(build_write_plan(gadget, identity, profile="uvc-uac2-mic")
                             [gadget / "idProduct"], "0x4e56")

    def test_default_still_rejects_uac2(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            gadget = self.make_gadget(Path(temp))
            (gadget / "functions" / "uac2.usb0").mkdir()
            with self.assertRaisesRegex(RuntimeError, "non-UVC"):
                build_write_plan(gadget, Identity.private_test())

    def test_explicit_composite_accepts_capture_only(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            gadget = self.make_gadget(Path(temp))
            audio = gadget / "functions" / "uac2.usb0"
            audio.mkdir()
            (audio / "c_chmask").write_text("0x1\n", encoding="ascii")
            (audio / "p_chmask").write_text("0\n", encoding="ascii")
            config = gadget / "configs" / "c.1"
            config.mkdir(parents=True)
            for name in ("uvc.usb0", "uac2.usb0"):
                (config / name).symlink_to(gadget / "functions" / name, target_is_directory=True)
            plan = build_write_plan(gadget, Identity.private_test(), profile="uvc-uac2-mic")
            self.assertEqual(plan[gadget / "idProduct"], "0x0001")
            self.assertEqual(len(plan), 6)

    def test_composite_rejects_playback_and_extras(self) -> None:
        for extra in ("", "hid.usb0", "mass_storage.usb0", "ecm.usb0", "acm.usb0", "uac1.usb1"):
            with self.subTest(extra=extra), tempfile.TemporaryDirectory() as temp:
                gadget = self.make_gadget(Path(temp))
                audio = gadget / "functions" / "uac2.usb0"
                audio.mkdir()
                (audio / "c_chmask").write_text("1", encoding="ascii")
                (audio / "p_chmask").write_text("1" if not extra else "0", encoding="ascii")
                if extra:
                    (gadget / "functions" / extra).mkdir()
                with self.assertRaises(RuntimeError):
                    build_write_plan(gadget, Identity.private_test(), profile="uvc-uac2-mic")

    def test_composite_rejects_missing_or_invalid_capture(self) -> None:
        for capture in (None, "0", "bogus"):
            with self.subTest(capture=capture), tempfile.TemporaryDirectory() as temp:
                gadget = self.make_gadget(Path(temp))
                audio = gadget / "functions" / "uac2.usb0"
                audio.mkdir()
                (audio / "p_chmask").write_text("0", encoding="ascii")
                if capture is not None:
                    (audio / "c_chmask").write_text(capture, encoding="ascii")
                with self.assertRaises(RuntimeError):
                    build_write_plan(gadget, Identity.private_test(), profile="uvc-uac2-mic")

    def test_unknown_profile_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(ValueError, "profile"):
                build_write_plan(self.make_gadget(Path(temp)), Identity.private_test(), profile="anything")

    def test_composite_rejects_unlinked_or_unapproved_config_functions(self) -> None:
        for linked in ((), ("uvc.usb0", "uac2.usb0", "hid.usb0")):
            with self.subTest(linked=linked), tempfile.TemporaryDirectory() as temp:
                gadget = self.make_gadget(Path(temp))
                audio = gadget / "functions" / "uac2.usb0"
                audio.mkdir()
                (audio / "c_chmask").write_text("1", encoding="ascii")
                (audio / "p_chmask").write_text("0", encoding="ascii")
                config = gadget / "configs" / "c.1"
                config.mkdir(parents=True)
                for name in linked:
                    target = gadget / "functions" / name
                    if not target.exists():
                        target.mkdir()
                    (config / name).symlink_to(target, target_is_directory=True)
                with self.assertRaises(RuntimeError):
                    build_write_plan(gadget, Identity.private_test(), profile="uvc-uac2-mic")

    def test_apply_writes_only_planned_descriptor_values(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            gadget = self.make_gadget(Path(temp))
            sentinel = gadget / "do-not-touch"
            sentinel.write_text("preserve", encoding="ascii")
            plan = build_write_plan(gadget, Identity.private_test())
            apply_write_plan(plan)
            for path, expected in plan.items():
                self.assertEqual(path.read_text(encoding="ascii"), expected)
            self.assertEqual(sentinel.read_text(encoding="ascii"), "preserve")


class CliTests(unittest.TestCase):
    def test_dry_run_is_default_and_profile_must_be_explicit(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            gadget = ConfigfsPlanTests().make_gadget(Path(temp))
            audio = gadget / "functions" / "uac2.usb0"
            audio.mkdir()
            (audio / "c_chmask").write_text("1", encoding="ascii")
            (audio / "p_chmask").write_text("0", encoding="ascii")
            config = gadget / "configs" / "c.1"
            config.mkdir(parents=True)
            for name in ("uvc.usb0", "uac2.usb0"):
                (config / name).symlink_to(gadget / "functions" / name)
            command = [sys.executable, "neelverse_uvc_identity.py", "--identity",
                       "identity/private-test.json", "--gadget", str(gadget)]
            root = Path(__file__).resolve().parents[1]
            default = subprocess.run(command, cwd=root, capture_output=True, text=True)
            self.assertNotEqual(default.returncode, 0)
            self.assertIn("non-UVC", default.stderr)
            explicit = subprocess.run(command + ["--profile", "uvc-uac2-mic"],
                                      cwd=root, capture_output=True, text=True)
            self.assertEqual(explicit.returncode, 0, explicit.stderr)
            self.assertIn("0x1209", explicit.stdout)
            self.assertEqual((gadget / "idVendor").read_text(), "0x1d6b")


if __name__ == "__main__":
    unittest.main()
