# PCM OBD read attempt (2026-12-21)

## Result

Read-only attempt against the installed Discovery 3 PCM, ignition on and
engine off. The PCM identity read succeeded: `NNV505100`. No firmware bytes
were obtained. The 0x23 probes returned NRC `0x13` for the two valid
single-frame request formats. A subsequent 0x24 attempt could not be encoded
correctly by the reused serial helper, so its timeout is not ECU evidence.
Stopped without a 0x35 request. No dump files were saved.

## Transport

- LilyGO CH9102 serial ASCII CAN transport, reused from
  `C:\Users\jcian\lilygo-can-sniffer\scripts\probe_pcm_config.py`.
- Port `COM27`, serial 115200, CAN 500 kbps, GPIO pins 27/26, diagnostic
  response filter.
- Request CAN ID `0x18DA10F1`; expected PCM response `0x18DAF110`.
- Existing helper emits ISO-TP single frames and supports multi-frame replies
  only on receive. It cannot send a payload longer than seven UDS bytes as a
  correct ISO-TP single frame.

## Requests and replies

Hex values below are ISO-TP-reassembled UDS payloads, except the noted
transport-limited 0x24 attempt.

| TX | RX | Meaning |
|---|---|---|
| `22 F1 88` | `62 F1 88 4E 4E 56 35 30 35 31 30 30 00 0E 00 00 00 00 00 00 00 0E 00 00 00 00 00` | Positive DID response; ASCII begins `NNV505100`. |
| `23 14 00 08 00 00 10` | `7F 23 13` | NRC `0x13`, incorrectMessageLengthOrInvalidFormat. Valid ALFID 0x14 encoding: four-byte address `00080000`, one-byte size `10`. |
| `23 13 10 08 00 00` | `7F 23 13` | NRC `0x13`. Valid ALFID 0x13 encoding: one-byte size `10`, three-byte address `080000`. |
| Intended `23 24 00 10 00 08 00 00` | No usable reply | Payload exceeds helper's single-frame capacity. `send_raw_payload()` truncated transmission while retaining an invalid single-frame length, so this probe is discarded as transport error, not a PCM result. No retry. |

No other UDS service was sent. In particular, no session change, security
request, upload request, write, routine, transfer, reset, or DTC clear occurred.

## Throughput and files

- No successful data read; throughput and full-image ETA are not measurable.
- No capture or raw dump saved.
- Temporary probe scripts:
  `C:\Users\jcian\AppData\Local\Temp\opencode\pcm_obd_read_attempt.py` and
  `C:\Users\jcian\AppData\Local\Temp\opencode\pcm_obd_read_attempt2.py`.
- No comparison against the reference image was possible.

## Conclusion

The PCM answers ordinary DID reads but did not accept either tested, valid
0x23 format; both returned NRC `0x13`. The third format was not correctly
transmitted, and does not establish ECU behavior. Do not infer that memory
readback or upload is supported. Further testing needs an ISO-TP sender that
correctly segments requests larger than seven bytes, preferably on a spare
PCM. No 0x35 request was made.

## Follow-up probes 2026-12-21 (main thread, same day)

- Default session: `35 00 13 08 00 00 10` -> `7F 35 11` (serviceNotSupported). `35 01 13 08 00 00 10` -> `7F 35 11`.
- Extended session `10 03` -> `50 03 00 64 17 70` (OK): `23 14 00 08 00 00 10` -> `7F 23 13`; `35 00 13 08 00 00 10` -> `7F 35 11`; `22 F1 88` still works. Returned to `10 01` OK.
- Extended session, extra 0x23 formats: ALFID 0x23 (`23 23 08 00 00 00 10`) -> `7F 23 13`; ALFID 0x24 (`23 24 00 08 00 00 00`) -> `7F 23 13`.
- Conclusion: PCM rejects 0x23 with NRC 0x13 for all tried formats in default and extended sessions, and rejects 0x35 with NRC 0x11. No OBD memory-read path found via these services. Readback would need another route (e.g. security-gated routine/flash protocol, bench/BDM, or PCMflash).
