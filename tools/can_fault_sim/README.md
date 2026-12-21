# CAN frame-drop emulator

`emulate_frame_drop.py` is an offline timing model for captured SavvyCAN traffic.
It learns the periods of PCM candidate frames and simulates a fault where one
frame stops or is skipped after a chosen time.

```console
python tools/can_fault_sim/emulate_frame_drop.py \
  --capture captures/drive-to-bunnings.csv.gz \
  --fault-at 10 --mode stop --stop-id 108CF1F0
```

Baseline periods measured from `drive-to-bunnings.csv.gz`:

| ID | Period |
|---|---:|
| `0x108CF1F0` (PCM Engine_Data candidate) | 20.0 ms |
| `0x17A9FFE0` | 20.0 ms |
| `0x17B1FFF0` | 20.0 ms |
| `0x17D5FFF0` | 40.0 ms |
| `0x17E80420` | 150 ms |
| `0x0979BAB0` | 10.0 ms |

For a stop at 10.000 s, the model reports the next scheduled `0x108CF1F0`
frame as the first missed frame (~10.012 s) and, for an assumed 100 ms receiver
timeout, a timeout crossing at ~10.092 s. The actual TCM timeout and the real
point where PCM stops transmitting must come from a synchronized full-bus
capture across the `F`/U2023 event; this script does not prove the PCM→TCM
fault by itself.
