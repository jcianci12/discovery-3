# L319 MY05 SDD available systems and how they are read (2026-12-24)

Source: extracted and decrypted all 50 `Program Files\JLR\IDS\Xml\L319_200400\*.exml`
from the SDD 130 VMDK (j-server). Every module EXML for L319 MY05 uses VERONA
29-bit physical addressing, fixed format. Request pattern `0x18DA<target>F1`,
response `0x18DAF1<target>` (matches PCM target `0x10 -> 0x18DA10F1/0x18DAF110`).

## Available systems (L319_200400 EXML, VERONA target / bus speed)

High-speed 500 kbps:

| Module | Target | Request / response |
|---|---:|---|
| PCM | `0x10` | `0x18DA10F1` / `0x18DAF110` (verified live) |
| CCM | `0x15` | `0x18DA15F1` / `0x18DAF115` |
| TCM | `0x18` | `0x18DA18F1` / `0x18DAF118` |
| TCCM (Transfer Case Control Module) | `0x19` | `0x18DA19F1` / `0x18DAF119` |
| RDCM | `0x1A` | `0x18DA1AF1` / `0x18DAF11A` |
| ATCM (All Terrain Control Module) | `0x1C` | `0x18DA1CF1` / `0x18DAF11C` |
| VDM (Vehicle Dynamics Module) | `0x20` | `0x18DA20F1` / `0x18DAF120` |
| PBM (Park Brake Module) | `0x2A` | `0x18DA2AF1` / `0x18DAF12A` |
| RLM (Ride Level Module) | `0x2B` | `0x18DA2BF1` / `0x18DAF12B` |
| SASM | `0x32` | `0x18DA32F1` / `0x18DAF132` |
| RCM | `0x58` | `0x18DA58F1` / `0x18DAF158` |
| IPC | `0x60` | `0x18DA60F1` / `0x18DAF160` |
| FLM | `0x70` | `0x18DA70F1` / `0x18DAF170` |

Medium-speed 125 kbps (MS-CAN; pass `--speed 125`):

| Module | Target |
|---|---:|
| AHCM | `0x0F` |
| BCM | `0x52` |
| ACM | `0x80` |
| FEM (variant A/B) | `0x61` or `0x8A` |
| SRM | `0x81` |
| AAM | `0x86` |
| TVM | `0x87` |
| REM | `0x8B` |
| DACMC | `0x8D` |
| TEL | `0x90` |
| HVAC | `0x98` |
| PAM | `0xB2` |
| TMC | `0x67` |
| TPM | `0xDA` |

No separate `ABS` EXML exists in this L319 set; the dynamics/ABS side is `VDM`
(target `0x20`). The earlier guessed ABS address `0x18DA28F1` should not be used.

## Correction: the `0x18DA1CF1 -> NNV502670` responder

SDD L319_200400 EXML maps target `0x1C` to **ATCM (All Terrain Control Module)**
— `ATCM.exml` declares `srcId=0x24 targetId=0x1C`, 500K 29-bit physical. TCCM is
a separate module at target `0x19` (`srcId=0x21 targetId=0x19`). The earlier
responder F188 `NNV502670` at request `0x18DA1CF1` therefore sits at the ATCM
address per SDD, even though public firmware lists label `NNV502670` (5H22-14D024-AA)
as "Transfer Case". Do not label it TCCM without live confirmation.

## How modules are read

- `*.exml` (connection): VERONA 29-bit physical fixed; identity + services.
- `MDX_*.exml` (data definitions): service-22 readable DIDs, sessions `01`/`03`.
  MY05 counts: TCM 12 DIDs, ATCM 11 (terrain-mode times/distances), IPC 7,
  PBM 3, TCCM 3 (D100, D129 adaption status/count, etc.), CCM 2, FLM 3, TEL 2,
  RCM 1, BCM 1, FEM 2, MDX_PCM_D 2 (others 0). VDM has no DID list (only "On
  demand self test"), so VDM fault codes via `19 02 FF` are the first read.
- Fault definitions: `L319_MY05_00` SPA/symptom files list DTC sets per module;
  MY05 TCM set has no U0401 (MY12 did). Read-only services: `22`, `19 02 FF`,
  `19 03/04/06` where supported.
- MS-CAN modules need `--speed 125`; the current `uds/uds_module.py` presets list
  each target and rate in the note (rate is not auto-applied).

## Read-only check order for the next plugged-in session

1. Adapter COM port visible; use the actual port.
2. PCM identity/DTC; then PCM `0x23` custom probe.
3. TCM identity + DTC + snapshots.
4. VDM/TCCM/ATCM/PBM/RLM/IPC identity/DTC (start with 500K systems; confirm each
   F188 content; no assumptions from address alone).
