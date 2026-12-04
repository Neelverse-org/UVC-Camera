# Security model

The descriptor utility is fail-closed:

- dry-run is the default;
- descriptor writes require an explicit `--apply` flag;
- the gadget must be unbound before descriptor changes;
- at least one UVC function must exist;
- default `camera-only` rejects any non-UVC function;
- opt-in `uvc-uac2-mic` requires exactly one UVC and one capture-only UAC2
  function, zero playback channels, and no extra function links;
- `1209:0001` is accepted only as a private-test identity;
- the checked-in `1209:4E56` example remains unconfirmed: its current public
  pid.codes description covers UVC only, not the composite;
- serial numbers must be unique-style printable ASCII values.

Never copy a third party's VID/PID. Never ship the shared testing PID.
Report security defects privately to the repository owner before publication.
