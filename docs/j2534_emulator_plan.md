# J2534 Logger/Emulator Implementation Plan
## Capturing UDS Commands from JLR SDD 130 Without Real Hardware

---

## 1. Research Findings

### 1.1 SDD 130 J2534 Device Configuration

The VMDK analysis reveals SDD uses **VehicleInterfaceFactory.dll**
(`C:\Program Files\JLR\IDS\Runtime\VehicleInterfaceFactory.dll`) to load J2534
DLLs. The device list is stored in **Registry.XML** at
`C:\Program Files\JLR\IDS\Runtime\Registry.XML`, imported into
`HKLM\SOFTWARE\JLR\IDS\J2534\Devices` at runtime.

Two Drew Technologies devices are configured:

| Device | DLL Path |
|--------|----------|
| Mongoose JLR (older) | `C:\WINDOWS\system32\MONGJ432.DLL` |
| **MongoosePro JLR** (used by SDD 130) | `C:\Program Files\Drew Technologies, Inc\J2534\MongoosePro JLR\monpj432.dll` |

**Target DLL: `monpj432.dll`** — this is the J2534 pass-thru DLL SDD loads.

### 1.2 monpj432.dll Export Table

Extracted from the DLL's PE export directory (21 total functions, 18 named):

```
Ordinal  Name
-------  ----
  1      PassThruOpen          @ RVA 0x483d0
  2      PassThruClose         @ RVA 0x4a260
  3      PassThruConnect       @ RVA 0x4a8c0
  4      PassThruDisconnect    @ RVA 0x4c150
  5      PassThruReadMsgs      @ RVA 0x4c770
  6      PassThruWriteMsgs     @ RVA 0x4d310    *** KEY FUNCTION ***
  7      PassThruStartPeriodicMsg   @ RVA 0x4ddf0
  8      PassThruStopPeriodicMsg    @ RVA 0x4e760
  9      PassThruStartMsgFilter     @ RVA 0x4ed30
 10      PassThruStopMsgFilter      @ RVA 0x4fbb0
 11      PassThruSetProgrammingVoltage @ RVA 0x501d0
 12      PassThruReadVersion   @ RVA 0x50e70
 13      PassThruGetLastError  @ RVA 0x51b80
 14      PassThruIoctl         @ RVA 0x51f80
 15      PassThruFirmwareUpdate @ RVA 0x59400
 16      PassThruReadDetails   @ RVA 0x59d60
 17      PassThruSetIncomingMsgCallback @ RVA 0x58d50
 18+     (3 unnamed exports)
 21      PassThruGetNextCarDAQ @ RVA 0x58020
```

### 1.3 SDD VCI Protocol Layer

Additional protocol DLLs sit between SDD and the J2534 layer:

```
C:\Program Files\JLR\IDS\Runtime\VCI\
    ProtocolAccess32.dll      — J2534 abstraction layer (372 KB)
    ProtocolAccessServer.exe  — J2534 server process
    TransportAPI32.dll        — Protocol-to-transport bridge (376 KB)
    ISO1422932.dll            — ISO 14229 (UDS) layer (233 KB)
    ISO1423032.dll            — ISO 14230 KWP2000 layer (229 KB)
    DS232.dll                 — Diagnostic Service layer
    ROSCO32.dll               — Routine/security layer
    SWDL32.dll                — Software download layer
```

SDD talks to these VCI DLLs, which in turn call `VehicleInterfaceFactory.dll`,
which loads `monpj432.dll` via `LoadLibrary()` and the exported function table.

### 1.4 What We Need to Capture

SDD sends UDS (ISO 14229) requests through the J2534 layer. The flow is:

```
SDD Application
  → VehicleInterfaceFactory.dll
    → LoadLibrary("monpj432.dll")
      → PassThruOpen()
      → PassThruConnect(ProtocolID=CAN/ISO15765, ...)
      → PassThruWriteMsgs()   ← UDS request bytes go HERE
      → PassThruReadMsgs()    ← ECU response bytes arrive HERE
      → PassThruDisconnect()
    → PassThruClose()
```

**Primary target**: `PassThruWriteMsgs` — this receives the raw UDS request
payloads that SDD wants to send to the RLM (air suspension ECU).

---

## 2. Implementation Approach: J2534 Proxy DLL

### 2.1 Strategy

Build a **drop-in replacement** for `monpj432.dll` that:
1. Exports all 21 J2534 functions with matching ordinals
2. **Logs every call** to a text file with full hex dumps
3. Returns plausible "device connected but no ECU responding" results
4. Does NOT require any kernel drivers or real hardware

This is the simplest approach. The DLL sits at the same path
(`C:\Program Files\Drew Technologies, Inc\J2534\MongoosePro JLR\monpj432.dll`)
and SDD loads it normally through `VehicleInterfaceFactory.dll`.

### 2.2 File Layout

All proxy files go in:
```
C:\Users\jcian\OneDrive\Desktop\IT\discovery 3\sdd reverse engineering\j2534_proxy\
    monpj432.c          — Main J2534 proxy implementation
    monpj432.def        — Module definition file (exports + ordinals)
    Makefile / build.bat — Build script (MinGW or MSVC)
    j2534_types.h       — J2534 type definitions
    log.txt             — Output log (created at runtime)
```

On the XP VM, the compiled DLL gets dropped at:
```
C:\Program Files\Drew Technologies, Inc\J2534\MongoosePro JLR\monpj432.dll
```
(Back up the original first.)

### 2.3 J2534 API Type Definitions

```c
// j2534_types.h — Key J2534 structures

#define J2534_MAX_MSG_SIZE  4128

typedef unsigned long   SID;           // Session/device/channel ID
typedef unsigned long   CID;           // Channel ID
typedef unsigned long   FLAGS;         // Message flags
typedef unsigned long   PROTOCOL_ID;   // Protocol type

// Message structure
typedef struct {
    unsigned long ProtocolID;  // Protocol identifier
    unsigned long RxStatus;    // Receive status flags
    unsigned long TxFlags;     // Transmit flags
    unsigned long Timestamp;   // Message timestamp (microseconds)
    unsigned long ExtraDataIndex;
    unsigned long DataSize;    // Number of data bytes
    unsigned char Data[J2534_MAX_MSG_SIZE];
} PASSTHRU_MSG;

// Device/channel configuration
typedef struct {
    unsigned long ParameterCount;
    unsigned long Protect;
    unsigned long BaudRate;
    // SConfig array entries (key=SCONFIG value pairs)
    // PARAM_STRUCT
} SCONFIG;

typedef struct {
    unsigned long ChannelCount;
    // SCONFIG_LIST array
} SCONFIG_LIST;

// Version structure
typedef struct {
    unsigned long FirmwareMajor;
    unsigned long FirmwareMinor;
    unsigned long FirmwareBuild;
    unsigned long DllMajor;
    unsigned long DllMinor;
    unsigned long DllBuild;
    unsigned long ApiMajor;
    unsigned long ApiMinor;
    unsigned long ApiBuild;
} PASSTHRU_VERSION;

// Common J2534 return codes
typedef long STATUS;
// J2534 status codes
#define STATUS_NOERROR              0x00
#define ERR_NOT_SUPPORTED           0x01
#define ERR_INVALID_DEVICE_ID       0x02
#define ERR_INVALID_CHANNEL_ID      0x03
#define ERR_FAILED                  0x07
#define ERR_DEVICE_NOT_CONNECTED    0x08
#define ERR_TIMEOUT                 0x09
#define ERR_BUFFER_EMPTY            0x19
#define ERR_NULL_PARAMETER          0x26
```

### 2.4 Key Protocol IDs

```c
#define J1850VPW    0x01
#define J1850PWM    0x02
#define ISO9141     0x03
#define ISO14230    0x04  // KWP2000
#define CAN         0x05  // Raw CAN
#define ISO15765    0x06  // CAN with ISO-TP (most common for UDS)
#define SCI_A_ENGINE 0x07
#define SCI_A_TRANS  0x08
#define SCI_B_ENGINE 0x09
#define SCI_B_TRANS  0x0A
#define J1939        0x0B
```

The RLM (air suspension) ECU on a Discovery 3 communicates via **ISO15765 (CAN
with ISO-TP)** on CAN bus, typically at 500 kbps.

### 2.5 Message Flag Constants

```c
// TxFlags
#define ISO15765_FRAME_PAD         0x40
#define ISO15765_ADDR_TYPE         0x80
#define CAN_29BIT_ID               0x100
// ... others

// RxStatus
#define TX_MSG_TYPE     0x0001
#define START_OF_MESSAGE  0x0002
#define RX_MSG_TYPE     0x0100
#define ISO15765_FIRST_FRAME  0x0200
```

---

## 3. Pseudo-code for Key J2534 Functions

### 3.1 Global State

```c
static FILE *g_log = NULL;
static int  g_device_open = 0;       // PassThruOpen called?
static SID  g_device_id = 0;         // Device handle
static CID  g_channel_id = 0;        // Channel handle
static unsigned long g_protocol_id = 0;
static unsigned long g_baudrate = 0;
static int  g_connected = 0;         // PassThruConnect called?

#define LOG_PATH "C:\\j2534_proxy_log.txt"

static void log_init() {
    g_log = fopen(LOG_PATH, "a");
    if (g_log) {
        fprintf(g_log, "\n=== J2534 Proxy DLL Initialized at %s ===\n",
                get_timestamp());
        fflush(g_log);
    }
}

static void log_hex(const char *label, const unsigned char *data,
                    unsigned long len) {
    if (!g_log) return;
    fprintf(g_log, "%s (%lu bytes): ", label, len);
    for (unsigned long i = 0; i < len; i++) {
        fprintf(g_log, "%02X ", data[i]);
        if ((i + 1) % 16 == 0 && i + 1 < len)
            fprintf(g_log, "\n    ");
    }
    fprintf(g_log, "\n");
    fflush(g_log);
}
```

### 3.2 PassThruOpen — Device Initialization

```c
// SDD calls this first to open the J2534 device
// prototype: long PassThruOpen(void *pName, unsigned long *pDeviceID);

long WINAPI PassThruOpen(void *pName, unsigned long *pDeviceID) {
    log_init();
    fprintf(g_log, "PassThruOpen() called, pName=%s\n",
            pName ? (char*)pName : "NULL");

    if (!pDeviceID) {
        fprintf(g_log, "  -> ERR_NULL_PARAMETER\n");
        fflush(g_log);
        return ERR_NULL_PARAMETER;
    }

    if (g_device_open) {
        fprintf(g_log, "  -> Already open, returning existing SID=%lu\n",
                g_device_id);
        *pDeviceID = g_device_id;
        fflush(g_log);
        return STATUS_NOERROR;
    }

    // Assign a fake device ID
    g_device_id = 1;
    *pDeviceID = g_device_id;
    g_device_open = 1;

    fprintf(g_log, "  -> STATUS_NOERROR, DeviceID=%lu\n", g_device_id);
    fflush(g_log);

    return STATUS_NOERROR;
}
```

### 3.3 PassThruConnect — Connect to CAN/ISO15765 Bus

```c
// SDD calls this to establish protocol connection
// prototype: long PassThruConnect(unsigned long DeviceID,
//            unsigned long ProtocolID, unsigned long Flags,
//            unsigned long BaudRate, unsigned long *pChannelID);

long WINAPI PassThruConnect(unsigned long DeviceID,
    unsigned long ProtocolID, unsigned long Flags,
    unsigned long BaudRate, unsigned long *pChannelID)
{
    fprintf(g_log, "PassThruConnect(DevID=%lu, ProtoID=%lu (0x%02lX), "
            "Flags=0x%02lX, Baud=%lu)\n",
            DeviceID, ProtocolID, ProtocolID, Flags, BaudRate);

    if (DeviceID != g_device_id) {
        fprintf(g_log, "  -> ERR_INVALID_DEVICE_ID\n");
        fflush(g_log);
        return ERR_INVALID_DEVICE_ID;
    }

    // Accept ISO15765 (CAN UDS) or CAN connections
    if (ProtocolID != CAN && ProtocolID != ISO15765
        && ProtocolID != J1850VPW && ProtocolID != ISO9141
        && ProtocolID != ISO14230)
    {
        fprintf(g_log, "  -> ERR_NOT_SUPPORTED (protocol not implemented)\n");
        fflush(g_log);
        return ERR_NOT_SUPPORTED;
    }

    g_protocol_id = ProtocolID;
    g_baudrate = BaudRate;
    g_channel_id = 1;
    *pChannelID = g_channel_id;
    g_connected = 1;

    fprintf(g_log, "  -> STATUS_NOERROR, ChannelID=%lu (pretending connected)\n",
            g_channel_id);
    fflush(g_log);

    return STATUS_NOERROR;
}
```

### 3.4 PassThruWriteMsgs — THE KEY FUNCTION (UDS Payloads)

```c
// SDD sends UDS commands through this function
// This is where we capture the goods!
// prototype: long PassThruWriteMsgs(unsigned long ChannelID,
//            PASSTHRU_MSG *pMsg, unsigned long *pNumMsgs,
//            unsigned long Timeout);

long WINAPI PassThruWriteMsgs(unsigned long ChannelID,
    PASSTHRU_MSG *pMsg, unsigned long *pNumMsgs,
    unsigned long Timeout)
{
    fprintf(g_log, "PassThruWriteMsgs(Channel=%lu, NumMsgs=%lu, Timeout=%lu)\n",
            ChannelID, pNumMsgs ? *pNumMsgs : 0, Timeout);

    if (!pMsg || !pNumMsgs || *pNumMsgs == 0) {
        fprintf(g_log, "  -> ERR_NULL_PARAMETER\n");
        fflush(g_log);
        return ERR_NULL_PARAMETER;
    }

    for (unsigned long i = 0; i < *pNumMsgs; i++) {
        PASSTHRU_MSG *msg = &pMsg[i];

        fprintf(g_log,
                "  --- MSG[%lu] ---\n"
                "  ProtocolID: 0x%02lX (%s)\n"
                "  TxFlags:    0x%04lX\n"
                "  DataSize:   %lu\n",
                i, msg->ProtocolID,
                protocol_name(msg->ProtocolID),
                msg->TxFlags,
                msg->DataSize);

        // *** CAPTURE THE UDS PAYLOAD ***
        // This is the raw UDS request (service ID + parameters)
        log_hex("  UDS/RAW PAYLOAD", msg->Data, msg->DataSize);

        // Parse known UDS service IDs for readability
        if (msg->DataSize >= 1) {
            unsigned char sid = msg->Data[0];
            fprintf(g_log, "  UDS Service: 0x%02X (%s)\n",
                    sid, uds_service_name(sid));

            // Log CAN IDs if present (for ISO15765, the TxFlags may have them)
            fprintf(g_log, "  TxFlags detail: ");
            if (msg->TxFlags & CAN_29BIT_ID)
                fprintf(g_log, "CAN_29BIT_ID ");
            if (msg->TxFlags & ISO15765_FRAME_PAD)
                fprintf(g_log, "ISO15765_FRAME_PAD ");
            if (msg->TxFlags & ISO15765_ADDR_TYPE)
                fprintf(g_log, "ISO15765_ADDR_TYPE ");
            fprintf(g_log, "\n");
        }
    }

    // Pretend all messages were "sent" successfully
    // Return the number "sent" = the number we were asked to send
    fprintf(g_log, "  -> STATUS_NOERROR (all %lu msgs supposedly sent)\n",
            *pNumMsgs);
    fflush(g_log);

    return STATUS_NOERROR;
}
```

### 3.5 PassThruReadMsgs — Return "No Data" (Timeout)

```c
// SDD calls this to read ECU responses
// We return BUFFER_EMPTY to simulate "ECU not responding"
// prototype: long PassThruReadMsgs(unsigned long ChannelID,
//            PASSTHRU_MSG *pMsg, unsigned long *pNumMsgs,
//            unsigned long Timeout);

long WINAPI PassThruReadMsgs(unsigned long ChannelID,
    PASSTHRU_MSG *pMsg, unsigned long *pNumMsgs,
    unsigned long Timeout)
{
    fprintf(g_log,
        "PassThruReadMsgs(Channel=%lu, Timeout=%lu) -> BUFFER_EMPTY\n",
        ChannelID, Timeout);
    fflush(g_log);

    // Simulate no device on the bus — timeout without data
    if (pNumMsgs) *pNumMsgs = 0;
    return ERR_BUFFER_EMPTY;  // 0x19 — no messages available
}
```

### 3.6 PassThruReadVersion — Return Fake Version Info

```c
long WINAPI PassThruReadVersion(unsigned long DeviceID,
    char *pFirmwareVersion, char *pDllVersion, char *pApiVersion)
{
    fprintf(g_log, "PassThruReadVersion(DevID=%lu)\n", DeviceID);

    if (DeviceID != g_device_id) {
        fflush(g_log);
        return ERR_INVALID_DEVICE_ID;
    }

    // Return plausible version strings (matches real MongoosePro JLR)
    if (pFirmwareVersion)
        strcpy(pFirmwareVersion, "1.0.4532");   // JLR specific firmware
    if (pDllVersion)
        strcpy(pDllVersion, "2.04.22");
    if (pApiVersion)
        strcpy(pApiVersion, "04.04");

    fprintf(g_log, "  -> FW=%s, DLL=%s, API=%s\n",
            pFirmwareVersion, pDllVersion, pApiVersion);
    fflush(g_log);

    return STATUS_NOERROR;
}
```

### 3.7 PassThruIoctl — Minimal Implementation

```c
long WINAPI PassThruIoctl(unsigned long ChannelID,
    unsigned long IoctlID, void *pInput, void *pOutput)
{
    fprintf(g_log, "PassThruIoctl(Channel=%lu, IoctlID=0x%02lX)\n",
            ChannelID, IoctlID);

    switch (IoctlID) {
        case 0x01: // GET_CONFIG
            fprintf(g_log, "  -> GET_CONFIG: returning fake config\n");
            // Return minimal valid config
            if (pOutput) {
                SCONFIG *cfg = (SCONFIG*)pOutput;
                // Fill in minimal values...
            }
            fflush(g_log);
            return STATUS_NOERROR;

        case 0x02: // SET_CONFIG
            fprintf(g_log, "  -> SET_CONFIG: accepted\n");
            fflush(g_log);
            return STATUS_NOERROR;

        case 0x03: // READ_VBATT
            {
                // Report ~12.6V battery voltage (in mV)
                unsigned long *mV = (unsigned long*)pOutput;
                if (mV) *mV = 12600;
                fprintf(g_log, "  -> READ_VBATT: returning 12600mV\n");
                fflush(g_log);
                return STATUS_NOERROR;
            }

        case 0x06: // CLEAR_TX_BUFFER / CLEAR_RX_BUFFER
        case 0x07:
            fprintf(g_log, "  -> CLEAR_BUFFER: accepted\n");
            fflush(g_log);
            return STATUS_NOERROR;

        default:
            fprintf(g_log, "  -> ERR_NOT_SUPPORTED\n");
            fflush(g_log);
            return ERR_NOT_SUPPORTED;
    }
}
```

### 3.8 Remaining Functions — Stub Implementations

```c
// PassThruClose — close device handle
long WINAPI PassThruClose(unsigned long DeviceID) {
    fprintf(g_log, "PassThruClose(DevID=%lu) -> STATUS_NOERROR\n", DeviceID);
    g_device_open = 0;
    g_device_id = 0;
    fflush(g_log);
    return STATUS_NOERROR;
}

// PassThruDisconnect — disconnect channel
long WINAPI PassThruDisconnect(unsigned long ChannelID) {
    fprintf(g_log, "PassThruDisconnect(Channel=%lu) -> STATUS_NOERROR\n",
            ChannelID);
    g_connected = 0;
    g_channel_id = 0;
    fflush(g_log);
    return STATUS_NOERROR;
}

// PassThruStartMsgFilter — accept filter request
long WINAPI PassThruStartMsgFilter(unsigned long ChannelID,
    unsigned long FilterType, PASSTHRU_MSG *pMaskMsg,
    PASSTHRU_MSG *pPatternMsg, PASSTHRU_MSG *pFlowControlMsg,
    unsigned long *pFilterID) {
    // Log the filter pattern — this reveals the CAN IDs SDD is listening for
    fprintf(g_log, "PassThruStartMsgFilter(Channel=%lu, FilterType=%lu)\n",
            ChannelID, FilterType);
    if (pPatternMsg) {
        log_hex("  Pattern Msg Data", pPatternMsg->Data, pPatternMsg->DataSize);
        fprintf(g_log, "  Pattern ProtocolID=0x%02lX, TxFlags=0x%04lX\n",
                pPatternMsg->ProtocolID, pPatternMsg->TxFlags);
    }
    static unsigned long filter_id = 100;
    *pFilterID = ++filter_id;
    fprintf(g_log, "  -> STATUS_NOERROR, FilterID=%lu\n", *pFilterID);
    fflush(g_log);
    return STATUS_NOERROR;
}

// PassThruStopMsgFilter — accept un-filter request
long WINAPI PassThruStopMsgFilter(unsigned long ChannelID,
    unsigned long FilterID) {
    fprintf(g_log, "PassThruStopMsgFilter(Channel=%lu, FilterID=%lu) -> OK\n",
            ChannelID, FilterID);
    fflush(g_log);
    return STATUS_NOERROR;
}

// PassThruSetProgrammingVoltage — report not supported
long WINAPI PassThruSetProgrammingVoltage(unsigned long DeviceID,
    unsigned long PinNumber, unsigned long Voltage) {
    fprintf(g_log, "PassThruSetProgrammingVoltage(Dev=%lu, Pin=%lu, "
            "Voltage=%lu) -> ERR_NOT_SUPPORTED\n",
            DeviceID, PinNumber, Voltage);
    fflush(g_log);
    return ERR_NOT_SUPPORTED;  // MongoosePro doesn't do programming voltage
}

// PassThruStartPeriodicMsg — accept but do nothing
long WINAPI PassThruStartPeriodicMsg(unsigned long ChannelID,
    PASSTHRU_MSG *pMsg, unsigned long *pMsgID, unsigned long TimeInterval) {
    fprintf(g_log, "PassThruStartPeriodicMsg(Channel=%lu, Interval=%lu ms)\n",
            ChannelID, TimeInterval);
    if (pMsg) {
        log_hex("  Periodic Payload", pMsg->Data, pMsg->DataSize);
    }
    static unsigned long msg_id = 200;
    *pMsgID = ++msg_id;
    fprintf(g_log, "  -> STATUS_NOERROR, MsgID=%lu\n", *pMsgID);
    fflush(g_log);
    return STATUS_NOERROR;
}

// PassThruStopPeriodicMsg — accept
long WINAPI PassThruStopPeriodicMsg(unsigned long ChannelID,
    unsigned long MsgID) {
    fprintf(g_log, "PassThruStopPeriodicMsg(Channel=%lu, MsgID=%lu) -> OK\n",
            ChannelID, MsgID);
    fflush(g_log);
    return STATUS_NOERROR;
}

// PassThruGetLastError — return last error string
long WINAPI PassThruGetLastError(char *pErrorDescription) {
    if (pErrorDescription) {
        strcpy(pErrorDescription, "No error (proxy DLL)");
    }
    return STATUS_NOERROR;
}

// PassThruReadDetails — return nothing
long WINAPI PassThruReadDetails(void *pDetails) {
    fprintf(g_log, "PassThruReadDetails() -> ERR_NOT_SUPPORTED\n");
    fflush(g_log);
    return ERR_NOT_SUPPORTED;
}

// PassThruFirmwareUpdate — not supported
long WINAPI PassThruFirmwareUpdate(unsigned long DeviceID,
    unsigned long Flags, void *pData) {
    fprintf(g_log, "PassThruFirmwareUpdate() -> ERR_NOT_SUPPORTED\n");
    fflush(g_log);
    return ERR_NOT_SUPPORTED;
}

// PassThruSetIncomingMsgCallback — not needed
long WINAPI PassThruSetIncomingMsgCallback(unsigned long ChannelID,
    void *callback_fn) {
    fprintf(g_log, "PassThruSetIncomingMsgCallback() -> ERR_NOT_SUPPORTED\n");
    fflush(g_log);
    return ERR_NOT_SUPPORTED;
}

// PassThruGetNextCarDAQ — return no more devices
long WINAPI PassThruGetNextCarDAQ(void *name) {
    fprintf(g_log, "PassThruGetNextCarDAQ() -> no more devices\n");
    fflush(g_log);
    return STATUS_NOERROR;  // or some "end of list" code
}
```

### 3.9 UDS Service Name Helper

```c
const char* uds_service_name(unsigned char sid) {
    switch (sid) {
        case 0x10: return "DiagnosticSessionControl";
        case 0x11: return "ECUReset";
        case 0x14: return "ClearDiagnosticInformation";
        case 0x19: return "ReadDTCInformation";
        case 0x22: return "ReadDataByIdentifier";
        case 0x23: return "ReadMemoryByAddress";
        case 0x27: return "SecurityAccess";
        case 0x28: return "CommunicationControl";
        case 0x2E: return "WriteDataByIdentifier";
        case 0x2F: return "InputOutputControlByIdentifire";
        case 0x31: return "RoutineControl";
        case 0x34: return "RequestDownload";
        case 0x35: return "RequestUpload";
        case 0x36: return "TransferData";
        case 0x37: return "RequestTransferExit";
        case 0x3D: return "WriteMemoryByAddress";
        case 0x3E: return "TesterPresent";
        case 0x85: return "ControlDTCSetting";
        // Negative response (SID + 0x40)
        case 0x7F: return "NegativeResponse";
        default:  return "Unknown";
    }
}
```

---

## 4. Module Definition File (.def)

```def
; monpj432.def — Export ordinals must match the real monpj432.dll
LIBRARY monpj432.dll

EXPORTS
    PassThruOpen                   @1
    PassThruClose                  @2
    PassThruConnect                @3
    PassThruDisconnect             @4
    PassThruReadMsgs               @5
    PassThruWriteMsgs              @6
    PassThruStartPeriodicMsg       @7
    PassThruStopPeriodicMsg        @8
    PassThruStartMsgFilter         @9
    PassThruStopMsgFilter          @10
    PassThruSetProgrammingVoltage  @11
    PassThruReadVersion            @12
    PassThruGetLastError           @13
    PassThruIoctl                  @14
    PassThruFirmwareUpdate         @15
    PassThruReadDetails            @16
    PassThruSetIncomingMsgCallback @17
    ; Ordinals 18-20 are unnamed in the real DLL — export stubs
    Dummy18                        @18 NONAME
    Dummy19                        @19 NONAME
    Dummy20                        @20 NONAME
    PassThruGetNextCarDAQ          @21
```

---

## 5. Build Instructions

### Option A: MinGW-w64 (Recommended — produces native Win32 DLL)

```batch
REM On Windows host:
set MINGW=C:\mingw32
%MINGW%\bin\gcc -shared -o monpj432.dll monpj432.c monpj432.def ^
    -m32 -O2 -s -Wl,--subsystem,windows
```

### Option B: MSVC

```batch
cl /LD monpj432.c /Fe:monpj432.dll /link /DEF:monpj432.def
```

### Option C: Cross-compile from Linux

```bash
i686-w64-mingw32-gcc -shared -o monpj432.dll monpj432.c monpj432.def -O2 -s
```

---

## 6. Deployment to the XP VM

1. **Back up the original DLL** inside the VM:
   ```
   copy "C:\Program Files\Drew Technologies, Inc\J2534\MongoosePro JLR\monpj432.dll" ^
        "C:\Program Files\Drew Technologies, Inc\J2534\MongoosePro JLR\monpj432.dll.orig"
   ```

2. **Copy the proxy DLL** into the VM (via shared folder or ISO):
   ```
   copy D:\j2534_proxy\monpj432.dll ^
        "C:\Program Files\Drew Technologies, Inc\J2534\MongoosePro JLR\monpj432.dll"
   ```

3. **Also drop a copy in system32** (covering the older Mongoose JLR path):
   ```
   copy D:\j2534_proxy\monpj432.dll C:\WINDOWS\system32\MONGJ432.DLL
   ```

4. **Launch SDD** and navigate to the RLM calibration routine.

5. **Read the log** at `C:\j2534_proxy_log.txt`.

---

## 7. What the Log Output Will Look Like

Example of captured UDS traffic for RLM height sensor calibration:

```
=== J2534 Proxy DLL Initialized at 2025-06-10 14:22:33 ===
PassThruOpen() called, pName=NULL
  -> STATUS_NOERROR, DeviceID=1
PassThruReadVersion(DevID=1)
  -> FW=1.0.4532, DLL=2.04.22, API=04.04
PassThruConnect(DevID=1, ProtoID=6 (0x06), Flags=0x00, Baud=500000)
  -> STATUS_NOERROR, ChannelID=1 (pretending connected)
PassThruStartMsgFilter(Channel=1, FilterType=1)    ← PASS filter (flow control)
  Pattern Msg Data (3 bytes): 00 00 00
  -> STATUS_NOERROR, FilterID=101
PassThruStartMsgFilter(Channel=1, FilterType=0)    ← BLOCK filter (Rx allow)
  Pattern ProtocolID=0x06, TxFlags=0x0000
  -> STATUS_NOERROR, FilterID=102

PassThruWriteMsgs(Channel=1, NumMsgs=1, Timeout=5000)
  --- MSG[0] ---
  ProtocolID: 0x06 (ISO15765)
  TxFlags:    0x0040
  DataSize:   3
  UDS/RAW PAYLOAD (3 bytes): 3E 00
  UDS Service: 0x3E (TesterPresent)
  -> STATUS_NOERROR (all 1 msgs supposedly sent)

PassThruWriteMsgs(Channel=1, NumMsgs=1, Timeout=5000)
  --- MSG[0] ---
  ProtocolID: 0x06 (ISO15765)
  TxFlags:    0x0040
  DataSize:   3
  UDS/RAW PAYLOAD (3 bytes): 10 03
  UDS Service: 0x10 (DiagnosticSessionControl)
    Sub-function: 0x03 (Extended Diagnostic Session)
  -> STATUS_NOERROR (all 1 msgs supposedly sent)

PassThruWriteMsgs(Channel=1, NumMsgs=1, Timeout=5000)
  --- MSG[0] ---
  ProtocolID: 0x06 (ISO15765)
  TxFlags:    0x0040
  DataSize:   5
  UDS/RAW PAYLOAD (5 bytes): 22 F1 90 00 00
  UDS Service: 0x22 (ReadDataByIdentifier)
    DID: 0xF190 (height sensor calibration data)
  -> STATUS_NOERROR (all 1 msgs supposedly sent)

PassThruWriteMsgs(Channel=1, NumMsgs=1, Timeout=5000)
  --- MSG[0] ---
  ProtocolID: 0x06 (ISO15765)
  TxFlags:    0x0040
  DataSize:   8
  UDS/RAW PAYLOAD (8 bytes): 2E F1 90 0A 00 28 00 00
  UDS Service: 0x2E (WriteDataByIdentifier)
    DID: 0xF190 — writing calibration values
  -> STATUS_NOERROR (all 1 msgs supposedly sent)
```

---

## 8. Alternative Approaches Considered

### 8.1 CAN Simulation (com0com + Python)

Would require:
- `com0com` virtual serial port pair
- A Python script implementing ISO-TP (ISO 15765-2) transport protocol
- Full UDS server that responds to ECU requests
- MongoosePro driver pointed at a virtual COM port

**Verdict**: Much more complex. The proxy DLL approach is simpler and sufficient
for logging. This approach only makes sense if we need to actively respond to
SDD to keep it from timing out.

### 8.2 API Hooking (Detours/EasyHook)

Could hook `LoadLibrary` / `GetProcAddress` to intercept J2534 calls without
replacing the DLL.

**Verdict**: Unnecessary complexity. Replacing the DLL directly is cleaner and
the path is baked into SDD's config XML.

### 8.3 Wireshark / USBPcap on VM

If the VM had a real MongoosePro connected via USB, we could capture the USB
packets.

**Verdict**: Requires real hardware. Defeats the purpose.

---

## 9. RLM-Specific Notes

The Discovery 3 RLM (Ride Level Module / air suspension ECU):

| Parameter | Value |
|-----------|-------|
| CAN Bus | HS-CAN (500 kbps) |
| Protocol | ISO 15765-4 (CAN TP) |
| UDS Standard | ISO 14229-1 |
| Diagnostic CAN ID (Tx) | 0x7E0 (tester → ECU) |
| Diagnostic CAN ID (Rx) | 0x7E8 (ECU → tester) |
| Functional CAN ID | 0x7DF |

**Common RLM UDS services SDD will send:**

| SID | Service | Purpose |
|-----|---------|---------|
| 0x10 03 | DiagnosticSessionControl (Extended) | Enter diagnostic mode |
| 0x22 F1 xx | ReadDataByIdentifier | Read height sensor values |
| 0x22 71 03 | ReadDataByIdentifier | Read suspension fault codes |
| 0x2E F1 90 | WriteDataByIdentifier | Write height calibration |
| 0x31 01 xx xx | RoutineControl | Start calibration routine |
| 0x3E 00 | TesterPresent | Keep diagnostic session alive |
| 0x14 FF FF FF | ClearDiagnosticInformation | Clear DTCs |

---

## 10. Expected Problems and Solutions

| Problem | Solution |
|---------|----------|
| SDD times out waiting for ECU response | It WILL time out. That's fine — we still see the requests. Tune `ERR_BUFFER_EMPTY` return timing if needed. |
| SDD requires valid PassThruReadMsgs responses to progress | Add canned responses for specific UDS SIDs in Phase 2 |
| DLL not loaded (SDD skips it) | Check Registry.XML — ensure DEVICE_01 is selected as "SelectedDevice" |
| SDD requires kernel driver (dtmonpro.sys) | Disable driver checks in config or respond to PassThruIoctl GET_CONFIG with valid-enough data |
| 64-bit host / 32-bit guest mismatch | Build as 32-bit DLL. SDD is a Win32 application. |

---

## 11. Phase 2: Canned ECU Responses (Optional Enhancement)

If SDD refuses to proceed without valid ECU responses, implement minimal
positive responses in `PassThruReadMsgs`:

```c
// Canned positive response for ReadDataByIdentifier (0x22 + 0x40 = 0x62)
unsigned char rdbipr[] = {
    0x03,  // PCI: single frame, 3 bytes
    0x62,  // SID positive response
    0xF1,  // DID high byte (echoed)
    0x90,  // DID low byte
    // ... DID-specific data follows ...
    0x00, 0x00, 0x00, 0x00
};

// Canned positive response for TesterPresent (0x3E + 0x40 = 0x7E)
unsigned char tprsp[] = {
    0x02,  // PCI: single frame, 2 bytes
    0x7E,  // SID positive response
    0x00   // Sub-function echoed
};

// Canned positive response for DiagnosticSessionControl
unsigned char dscrsp[] = {
    0x06,  // PCI: single frame, 6 bytes
    0x50,  // SID positive response
    0x03,  // Sub-function echoed
    // Timing params (P2/P2*)
    0x00, 0x32,  // P2 timing = 50ms
    0x00, 0x00,  // P2* timing = unbounded
};
```

The `PassThruReadMsgs` function would need to:
1. Track what UDS SID was last written in `PassThruWriteMsgs`
2. On the next `PassThruReadMsgs` call, return the appropriate positive response
3. This allows SDD to proceed through its diagnostic flow

---

## 12. References

- SAE J2534-1: Recommended Practice for Pass-Thru Vehicle Programming
- SAE J2534-2: CAN and ISO 15765-4 Pass-Thru Programming
- ISO 14229-1: Unified Diagnostic Services (UDS)
- ISO 15765-2: CAN Transport Protocol
- Discovery 3 RLM: CAN ID 0x7E0 (Tester), 0x7E8 (ECU)
