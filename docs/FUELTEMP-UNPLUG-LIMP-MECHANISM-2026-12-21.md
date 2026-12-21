# Fuel-temperature unplug and limp mechanism (2026-12-21)

## Mechanism in five bullets

- **Proven:** DID `0x168E` is converted to byte RAM `0x7FBEA2`; `FUN_0047DA78` writes post-FMEM byte `0x7FBEA3` (`r13-0x414D`).
- **Proven:** one control-status gate in `FUN_0043C93C` accepts post-FMEM fuel temperature only inside raw-byte window `0x5A..0xAA` (about `-44.0..+44.9 °C` under the supplied SDD linear scale). It clears `0x7FBF29` if temperature is outside.
- **Proven:** reported unplugged raw `0x5D` is inside that window; FMEM substitute `0xBD` and observed connected readings around `0xBB..0xCE` are outside its upper bound.
- **Proven:** this gate feeds status/state selection (`0x7FBF24`, then `0x7FBEC9` and state/map calculations). It is **not proven** to write a torque cap, fuel limit, rail-pressure setpoint, PCV/VCV override, DTC, or named limp flag.
- **Conclusion:** unplugging plausibly avoids this particular temperature-window veto, but static evidence does not establish why the vehicle avoids full limp. P0087 reaction, temperature-path contribution, or interaction remains unresolved. Unplugged operation also removes trustworthy hot-fuel input; this is not a repair or safe calibration.

## Source and scope

Offline static analysis only; no vehicle, COM port, network, or PCM writes. Image `NNV505100.bin`, base `0x80000`, PowerPC BE; SHA-256 `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`. RAM base `r13=0x7FFFF0`; calibration base `r2=0x848230`.

## Sensor, FMEM, and byte values

1. DID descriptor at `0xAE068` maps DID `0x168E` to RAM `0x7FBEA2`.
2. `FUN_000922EC` (`0x922EC`) computes/stores the pre-FMEM byte at `0x7FBEA2` via `FUN_00406C80(&PTR_DAT_0040E0D8)`; lookup data begins at `0x86745A`.
3. `FUN_0047DA78` checks FMEM flag `0x7FBB7A` (`r13-0x4476`). At store `0x47DAC4`, clear flag copies `0x7FBEA2` to `0x7FBEA3`; set flag selects calibration byte `0x867F62 = 0xBD`.
4. SDD scale supplied for this DID: `°C = raw × 1.111111 − 144`. Therefore:

| Raw | °C (approx.) | Context |
|---:|---:|---|
| `0x5A` | `-44.0` | lower bound |
| `0x5D` | `-40.7` | reported unplugged reading |
| `0xAA` | `+44.9` | upper bound |
| `0xBB` | `+63.8` | observed aftermarket cold-soak byte |
| `0xBD` | `+66.0` | FMEM substitute / observed aftermarket byte |
| `0xCE` | `+85.0` | byte corresponding to proposed 85 °C point; not proven as this gate's threshold |

Scanner/tool DID identity and converter differences remain a caveat for user-observed values.

## Exact temperature gate and dataflow

`FUN_0043C93C` (`0x43C93C`), decompile `laneA\dec_43CCDC.c`, instructions represented around `0x43CCDC`:

- Calibration byte `r2-0x415B` resolves to `0x8440D5 = 0x5A`.
- Calibration byte `r2-0x415C` resolves to `0x8440D4 = 0xAA`.
- The nested veto at decompile lines 168–180 tests `fuel_temp < 0x5A` or `fuel_temp > 0xAA`, among other conditions. Either temperature comparison makes the combined veto true and stores zero to `r13-0x40C7 = 0x7FBF29` (store sites `0x43CDF8` / `0x43CE6C`).
- On no veto, it stores one to `0x7FBF29` (around `0x43CE6C`); additional state checks determine `cVar18`, stored at `r13-0x40CC = 0x7FBF24` (`0x43CE74`). The mode/state path uses this value later, including `FUN_0043B580` to form `0x7FBEC9`.

Text dataflow:

```text
DID 0x168E -> 0x7FBEA2 -> FUN_0047DA78 FMEM mux -> 0x7FBEA3
                                                   |
                              compare 0x5A <= temp <= 0xAA
                                                   |
                            veto/status 0x7FBF29 -> 0x7FBF24
                                                   |
                                      state/mode 0x7FBEC9
```

For raw `0x5D`, both temperature comparisons pass. Raw `0xBD` fails the upper comparison. This proves a difference in this clause, not that temperature alone determines the status: the same veto expression includes other independent conditions.

## Other direct fuel-temperature calculation

`FUN_0043AB5C` (`0x43AB5C`; decompile `laneA\dec_43AB88.c`) is a separate direct consumer. It tests post-FMEM temperature against `DAT_0085B09B = 0x37` at the function entry. Under the supplied scale, `0x37` is about `-82.9 °C`, **not** 85 °C. The entry branch writes state byte `0x7FD17D` (`r13-0x2E73`) and normalized factor `0x7FB560` (`r13-0x4A90`); it then uses the factor in several calibration-derived halfword stores around `0x7FB574..0x7FB578`. The exact output semantics and actuator/torque destination were not established. Do not label this an 85 °C derate.

`FUN_00457648` (`0x457648`) also reads post-FMEM temperature and compares it with calibration byte `r2-0x4157`, but its resulting Boolean/state chain has not been traced to a named fault or actuator output. `FUN_00458FA8` uses fuel temperature as a calibration lookup input. Neither proves an 85 °C threshold or full-limp action.

## Limp/P0087 relationship: proven versus inferred

**Proven:** `FUN_0045710C` selects PCV/VCV requests at `0x7FB238`/`0x7FB23A`, can select overrides at `0x7F8A46`/`0x7F8A42` under flags `0x7F8A48`/`0x7F8A44`, and writes PCV duty `0x7FA454` / VCV duty `0x7FA452`. Existing P0087 trace does not establish an edge from this temperature gate to those overrides. Existing torque-path trace also does not establish a P0087-to-fuel/torque limiter or diagnostic reaction chain.

**Inferred, not proven:** if the connected sensor yields `0xBB..0xCE`, the temperature-window veto may suppress a control mode/status that remains eligible with unplugged `0x5D`; this could contribute to the observed mode difference. Vehicle observations support correlation only. They do not distinguish direct temperature effect from FMEM, sensor-circuit DTC behavior, P0087, or combined conditions.

**Not established:** an 85 °C threshold in this specific path; a direct temperature-to-torque/fuel cap; a rail-pressure setpoint change; a VCV/PCV override caused by this gate; the cause of full limp; and whether unplugged value is always pre-FMEM or itself substituted. Therefore describe the mechanism narrowly as a proven temperature-window control-status veto, not a proven limp bypass.

## Safety trade-off

An unplugged/open-circuit indication can keep the reported byte below the window's upper bound, but it cannot report actual hot fuel. This may suppress a temperature-qualified control state while separate fuel-temperature consumers still use substitute/input values. The binary analysis cannot validate the resulting engine protection or prove that every reaction is bypassed. Restore a correctly specified, healthy sensor and diagnose the P0087/sensor faults rather than treating disconnection as a fix.

## Evidence references

- `FMEM-FUELTEMP-DERATE-TRACE-2026-12-20.md`: exact window and status chain, especially sections “direct temperature window” and “status fanout.”
- `FMEM-P0087-REACTION-TRACE-2026-12-20.md`: request/output stage and limits on pressure/DTC attribution.
- `P0087-TORQUE-REACTION-2026-12-21.md`: no established fault-to-torque or pressure-to-fuel reaction edge.
- Decompiles: `C:\Users\jcian\AppData\Local\Temp\opencode\pcm_nnv505100\laneA\dec_43CCDC.c`, `dec_43AB88.c`; `laneB\dec_457648.c`, `dec_458fa8.c`; shared image/hash above.
