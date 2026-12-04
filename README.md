# Neelverse UVC Camera

Open-source USB Video Class identity and validation tooling for Linux
USB-gadget capable embedded appliances. The default policy is camera-only;
an explicit `uvc-uac2-mic` profile additionally permits a microphone-only
USB Audio Class 2 function. No speaker, HID, storage, network, or serial
function is permitted.

## USB identity

Private in-house testing:

- VID: `0x1209`
- PID: `0x0001`
- Manufacturer: `Neelverse Studios Private Limited`
- Product: `Neelverse UVC Camera`

`1209:0001` is the pid.codes shared testing identity. It is not unique and
MUST NOT be redistributed, sold, or manufactured.

Production identity (currently allocated for **UVC-only** use in pid.codes):

- VID: `0x1209`
- PID: `0x4E56`

**Do not ship the composite under `1209:4E56` yet.** The public pid.codes
allocation description must explicitly include UVC + microphone-only UAC2,
and the owner must review/approve that change before treating the composite
as permitted for production. The checked-in production example remains
`allocation_confirmed: false` and `composite_scope_confirmed: false`
deliberately. The first confirms the numeric allocation only; the second is
required to use that PID with the composite after the public registry scope
is approved. Neither flag is an automatic registry lookup.

## Safety properties

The tool refuses to alter a bound gadget. Its default `camera-only` policy
rejects any non-UVC function. The opt-in `uvc-uac2-mic` policy requires exactly
one UVC and one UAC2 function, a nonzero UAC2 capture channel mask
(`c_chmask`), zero playback channel mask (`p_chmask`), and configurations
linking only those two functions. Any extra function, including speaker,
HID, storage, Ethernet, or serial, is rejected. It modifies **only** VID,
PID, device revision, manufacturer, product, and serial descriptor files;
it neither creates a gadget nor sets audio/video formats. Validate actual USB
descriptors and host behavior separately before deployment.

## Test

```bash
python3 -m unittest discover -s tests -v
python3 scripts/validate_kit.py --allow-placeholders
```

## Dry-run

On a prepared but unbound UVC-only configfs gadget (default profile):

```bash
python3 neelverse_uvc_identity.py --identity identity/private-test.json --gadget /path/to/unbound/gadget
```

For a separately reviewed, unbound UVC + **capture-only UAC2** gadget,
select the composite profile explicitly; the command is still a dry run:

```bash
python3 neelverse_uvc_identity.py --identity identity/private-test.json --gadget /path/to/unbound/gadget --profile uvc-uac2-mic
```

After reviewing the plan in a private test environment, add `--apply` to
write only the six identity descriptors. Never distribute devices with
`1209:0001`. Production use of `1209:4E56` with the composite requires an
approved pid.codes scope update and distinct integration/host testing.

## Scope

This repository does not include proprietary activation/licensing systems,
Bluetooth bond data, credentials, customer data, or vendor-owned source code.
See `HARDWARE.md` for the platform disclosure.

## Licence

MIT, copyright Neelverse Studios Private Limited.
