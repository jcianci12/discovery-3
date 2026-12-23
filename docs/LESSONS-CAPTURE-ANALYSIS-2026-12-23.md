# Lessons: why the gearbox cascade was missed — 2026-12-23

## What happened

The December 19 rolling logs on disk held full-bus broadcast traffic and three
repeating 071C0AA0 state transitions. Previous work treated the P0087 evidence
as diagnostic-only, because `captures/p0087-event-2026-12-19.csv.gz` held only
0x18DAF110 replies. That was true of the archived file, not of the complete
rolling CSV set. No one compared the fault windows against baseline drives
until the driver tied the gearbox F to P0087.

Static searches were narrowed around an assumed mechanism (explicit invalid
marker, 0xFFFF sentinel, torque-monitor flags). They never found a candidate
partly because the natural first step — search recorded state transitions
across all bus IDs, then correlate — was not done.

Two smaller misses:

- The DBC `/64` scaling for 108CF1F0 was used in the logger without checking it
  against paired PID 0C replies already present in the logs. 17BDFFE0 matches
  within 18 rpm; 108CF1F0 does not.
- The TCM/ABS SDD files were reported absent after searching only the partial
  extraction. TCM.xml and ABS.xml sit in the source VMDK and list from
  `sdd130_vmdk_list.txt`; earlier extraction of PCM files only created the gap.

## Rules to apply next time

1. Inventory every capture file (including tool working directories such as
   `~/lilygo-can-sniffer/captures/rolling`) before declaring data unavailable.
   A single diagnostic-only archive does not describe the whole data set.
2. Before static reverse engineering, list all IDs observed, their state
   distributions, and changes within a window. Compare fault windows against
   normal drives. A state change in several IDs at one timestamp is a lead.
3. Validate every DBC candidate scaling against independent live readings
   (OBD/UDS) before building dashboards or estimates on it.
4. Search the source archive index or VMDK listing, not just extracted
   subfolders, when a file is reported missing.
5. When delegating, ask for anomaly/transition discovery across the raw data,
   not only confirmation of one hypothesis.
6. Distinguish first observation in a sampled log from true fault onset; use
   full-bus captures for ordering.
