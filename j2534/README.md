# monpj432 J2534 Proxy / LilyGO Bridge

Drop-in replacements for the JLR SDD 130 MongoosePro JLR J2534 DLL.

- `monpj432.c` builds a logger/emulator. It lets SDD load a fake connector and logs
  `PassThruWriteMsgs`, but it does not return vehicle responses.
- `monpj432_lilygo.c` builds a LilyGO-backed bridge. It lets SDD load a fake
  connector, opens the LilyGO serial port, sends CAN frames, and returns ISO-TP
  responses from the RLM.

## Build

Use a 32-bit Windows compiler because SDD 130 is a 32-bit application:

```bat
build.bat
```

For the LilyGO bridge:

```bat
build_lilygo.bat
```

Preferred compiler: MinGW-w64 i686 (`i686-w64-mingw32-gcc`).

## Install Logger in the SDD VM

1. Back up the original DLL:

```bat
copy "C:\Program Files\Drew Technologies, Inc\J2534\MongoosePro JLR\monpj432.dll" "%USERPROFILE%\Desktop\monpj432.original.dll"
```

2. Copy the built proxy DLL over it:

```bat
copy /Y monpj432.dll "C:\Program Files\Drew Technologies, Inc\J2534\MongoosePro JLR\monpj432.dll"
```

3. Start SDD and run the air suspension calibration path.

4. Collect the log:

```text
C:\j2534_proxy_log.txt
```

The useful records are `PassThruConnect`, `PassThruIoctl`, `PassThruStartMsgFilter`,
`PassThruStartPeriodicMsg`, and especially `PassThruWriteMsgs`.

## Install LilyGO Bridge in the SDD VM

The LilyGO bridge is for live testing when the vehicle is present.

1. Ensure the LilyGO has the command firmware:

```text
115200 baud
Commands: mode normal, pins 27 26, speed 500, start, tx <id> <data...>
Frame lines: <ms> ID=0x... DLC=n DATA=... EXT
```

2. Back up the original DLL if not already backed up:

```bat
copy "C:\Program Files\Drew Technologies, Inc\J2534\MongoosePro JLR\monpj432.dll" "%USERPROFILE%\Desktop\monpj432.original.dll"
```

3. Select the LilyGO COM port inside the VM. Default is `COM23`; override if
   VirtualBox presents a different port:

```bat
setx LILYGO_COM COM23
```

4. Copy the bridge over SDD's Mongoose DLL:

```bat
copy /Y monpj432_lilygo.dll "C:\Program Files\Drew Technologies, Inc\J2534\MongoosePro JLR\monpj432.dll"
```

5. Start SDD and run the air suspension calibration path.

6. Collect the bridge log:

```text
C:\j2534_lilygo_log.txt
```

## MY2007 Transport Target

From the SDD RLM XML, Discovery 3 MY2007 is `RLM_SYSTEM_A_1`:

```text
Protocol: ISO15765 / UDS
CAN speed: 500 kbps
ID type: 29-bit extended
Tester/request ID: 0x18DA2B33
ECU/response ID: 0x18DA332B
```

The bridge defaults to those IDs and also updates them when SDD installs an
ISO15765 message filter.
