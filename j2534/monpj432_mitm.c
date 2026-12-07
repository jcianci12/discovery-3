#include "j2534_types.h"

#include <stdarg.h>
#include <stdio.h>
#include <string.h>

#define DLL_EXPORT __declspec(dllexport)
#define STDCALL __stdcall

typedef J2534_STATUS (STDCALL *PFN_PassThruOpen)(void *, J2534_ULONG *);
typedef J2534_STATUS (STDCALL *PFN_PassThruClose)(J2534_ULONG);
typedef J2534_STATUS (STDCALL *PFN_PassThruConnect)(J2534_ULONG, J2534_ULONG, J2534_ULONG, J2534_ULONG, J2534_ULONG *);
typedef J2534_STATUS (STDCALL *PFN_PassThruDisconnect)(J2534_ULONG);
typedef J2534_STATUS (STDCALL *PFN_PassThruReadMsgs)(J2534_ULONG, PASSTHRU_MSG *, J2534_ULONG *, J2534_ULONG);
typedef J2534_STATUS (STDCALL *PFN_PassThruWriteMsgs)(J2534_ULONG, PASSTHRU_MSG *, J2534_ULONG *, J2534_ULONG);
typedef J2534_STATUS (STDCALL *PFN_PassThruStartPeriodicMsg)(J2534_ULONG, PASSTHRU_MSG *, J2534_ULONG *, J2534_ULONG);
typedef J2534_STATUS (STDCALL *PFN_PassThruStopPeriodicMsg)(J2534_ULONG, J2534_ULONG);
typedef J2534_STATUS (STDCALL *PFN_PassThruStartMsgFilter)(J2534_ULONG, J2534_ULONG, PASSTHRU_MSG *, PASSTHRU_MSG *, PASSTHRU_MSG *, J2534_ULONG *);
typedef J2534_STATUS (STDCALL *PFN_PassThruStopMsgFilter)(J2534_ULONG, J2534_ULONG);
typedef J2534_STATUS (STDCALL *PFN_PassThruSetProgrammingVoltage)(J2534_ULONG, J2534_ULONG, J2534_ULONG);
typedef J2534_STATUS (STDCALL *PFN_PassThruReadVersion)(J2534_ULONG, char *, char *, char *);
typedef J2534_STATUS (STDCALL *PFN_PassThruGetLastError)(char *);
typedef J2534_STATUS (STDCALL *PFN_PassThruIoctl)(J2534_ULONG, J2534_ULONG, void *, void *);
typedef J2534_STATUS (STDCALL *PFN_PassThruFirmwareUpdate)(J2534_ULONG, char *);
typedef J2534_STATUS (STDCALL *PFN_PassThruReadDetails)(J2534_ULONG, void *);
typedef J2534_STATUS (STDCALL *PFN_PassThruSetIncomingMsgCallback)(J2534_ULONG, void *, void *);
typedef J2534_STATUS (STDCALL *PFN_PassThruGetNextCarDAQ)(char *, J2534_ULONG *);
typedef J2534_STATUS (STDCALL *PFN_Reserved)(void);

static HMODULE g_real;
static FILE *g_log;

static PFN_PassThruOpen pOpen;
static PFN_PassThruClose pClose;
static PFN_PassThruConnect pConnect;
static PFN_PassThruDisconnect pDisconnect;
static PFN_PassThruReadMsgs pReadMsgs;
static PFN_PassThruWriteMsgs pWriteMsgs;
static PFN_PassThruStartPeriodicMsg pStartPeriodicMsg;
static PFN_PassThruStopPeriodicMsg pStopPeriodicMsg;
static PFN_PassThruStartMsgFilter pStartMsgFilter;
static PFN_PassThruStopMsgFilter pStopMsgFilter;
static PFN_PassThruSetProgrammingVoltage pSetProgrammingVoltage;
static PFN_PassThruReadVersion pReadVersion;
static PFN_PassThruGetLastError pGetLastError;
static PFN_PassThruIoctl pIoctl;
static PFN_PassThruFirmwareUpdate pFirmwareUpdate;
static PFN_PassThruReadDetails pReadDetails;
static PFN_PassThruSetIncomingMsgCallback pSetIncomingMsgCallback;
static PFN_Reserved pReserved18;
static PFN_Reserved pReserved19;
static PFN_Reserved pReserved20;
static PFN_PassThruGetNextCarDAQ pGetNextCarDAQ;

static const char *proto_name(J2534_ULONG id) {
    switch (id) {
    case 0x01: return "J1850VPW";
    case 0x02: return "J1850PWM";
    case 0x03: return "ISO9141";
    case 0x04: return "ISO14230";
    case 0x05: return "CAN";
    case 0x06: return "ISO15765";
    case 0x0B: return "J1939";
    default: return "?";
    }
}

static const char *svc_name(unsigned char sid) {
    switch (sid) {
    case 0x10: return "DiagnosticSessionControl";
    case 0x11: return "ECUReset";
    case 0x14: return "ClearDiagnosticInformation";
    case 0x19: return "ReadDTCInformation";
    case 0x22: return "ReadDataByIdentifier";
    case 0x27: return "SecurityAccess";
    case 0x2E: return "WriteDataByIdentifier";
    case 0x2F: return "InputOutputControlByIdentifier";
    case 0x31: return "RoutineControl";
    case 0x34: return "RequestDownload";
    case 0x36: return "TransferData";
    case 0x37: return "RequestTransferExit";
    case 0x3E: return "TesterPresent";
    case 0x50: return "Positive DiagnosticSessionControl";
    case 0x62: return "Positive ReadDataByIdentifier";
    case 0x67: return "Positive SecurityAccess";
    case 0x6E: return "Positive WriteDataByIdentifier";
    case 0x71: return "Positive RoutineControl";
    case 0x7E: return "Positive TesterPresent";
    case 0x7F: return "NegativeResponse";
    case 0x85: return "ControlDTCSetting";
    default: return "?";
    }
}

static void log_open(void) {
    if (!g_log) {
        g_log = fopen("C:\\j2534_mitm_log.txt", "a");
    }
}

static void log_line(const char *fmt, ...) {
    SYSTEMTIME st;
    va_list ap;
    log_open();
    if (!g_log) return;
    GetLocalTime(&st);
    fprintf(g_log, "%04u-%02u-%02u %02u:%02u:%02u.%03u ",
            st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute, st.wSecond, st.wMilliseconds);
    va_start(ap, fmt);
    vfprintf(g_log, fmt, ap);
    va_end(ap);
    fprintf(g_log, "\n");
    fflush(g_log);
}

static void log_hex(const char *label, const unsigned char *data, J2534_ULONG len) {
    J2534_ULONG i;
    log_open();
    if (!g_log || !data) return;
    fprintf(g_log, "    %s[%lu]:", label, len);
    for (i = 0; i < len; i++) {
        if (i % 16 == 0) fprintf(g_log, "\n      ");
        fprintf(g_log, "%02X ", data[i]);
    }
    fprintf(g_log, "\n");
    fflush(g_log);
}

static J2534_ULONG msg_can_id(const PASSTHRU_MSG *m, int *payload_offset) {
    J2534_ULONG id = 0;
    *payload_offset = 0;
    if (m && m->DataSize >= 4) {
        id = ((J2534_ULONG)m->Data[0] << 24) |
             ((J2534_ULONG)m->Data[1] << 16) |
             ((J2534_ULONG)m->Data[2] << 8) |
             (J2534_ULONG)m->Data[3];
        if (id <= 0x1FFFFFFF) {
            *payload_offset = 4;
        }
    }
    return id;
}

static void log_msg(const char *label, const PASSTHRU_MSG *m) {
    int off = 0;
    J2534_ULONG can_id;
    const unsigned char *payload;
    J2534_ULONG payload_len;
    if (!m) {
        log_line("%s: NULL", label);
        return;
    }
    can_id = msg_can_id(m, &off);
    payload = m->Data + off;
    payload_len = m->DataSize >= (J2534_ULONG)off ? m->DataSize - (J2534_ULONG)off : 0;
    log_line("%s ProtocolID=0x%lX(%s) RxStatus=0x%lX TxFlags=0x%lX Timestamp=%lu DataSize=%lu ExtraDataIndex=%lu CAN=0x%lX payload_len=%lu",
             label, m->ProtocolID, proto_name(m->ProtocolID), m->RxStatus, m->TxFlags,
             m->Timestamp, m->DataSize, m->ExtraDataIndex, can_id, payload_len);
    log_hex("RawData", m->Data, m->DataSize);
    if (payload_len) {
        log_hex("Payload", payload, payload_len);
        log_line("    UDS SID=0x%02X %s", payload[0], svc_name(payload[0]));
        if (payload_len >= 3 && (payload[0] == 0x22 || payload[0] == 0x2E || payload[0] == 0x2F)) {
            log_line("    DID=0x%02X%02X", payload[1], payload[2]);
        }
        if (payload_len >= 4 && payload[0] == 0x7F) {
            log_line("    NRC service=0x%02X code=0x%02X", payload[1], payload[2]);
        }
    }
}

static void log_config_list(const char *label, void *ptr) {
    SCONFIG_LIST *list = (SCONFIG_LIST *)ptr;
    J2534_ULONG i;
    if (!list || !list->ConfigPtr) return;
    log_line("  %s NumOfParams=%lu", label, list->NumOfParams);
    for (i = 0; i < list->NumOfParams; i++) {
        log_line("    Param=0x%lX Value=0x%lX (%lu)", list->ConfigPtr[i].Parameter, list->ConfigPtr[i].Value, list->ConfigPtr[i].Value);
    }
}

static FARPROC must_get(const char *name) {
    FARPROC p = GetProcAddress(g_real, name);
    if (!p) log_line("MISSING export %s", name);
    return p;
}

static void load_real(void) {
    char path[MAX_PATH];
    DWORD n;
    if (g_real) return;
    n = GetEnvironmentVariableA("REAL_MONPJ432", path, sizeof(path));
    if (n == 0 || n >= sizeof(path)) {
        strcpy(path, "monpj432_real.dll");
    }
    g_real = LoadLibraryA(path);
    log_line("LoadLibrary real='%s' -> %p gle=%lu", path, g_real, GetLastError());
    if (!g_real) return;

    pOpen = (PFN_PassThruOpen)must_get("PassThruOpen");
    pClose = (PFN_PassThruClose)must_get("PassThruClose");
    pConnect = (PFN_PassThruConnect)must_get("PassThruConnect");
    pDisconnect = (PFN_PassThruDisconnect)must_get("PassThruDisconnect");
    pReadMsgs = (PFN_PassThruReadMsgs)must_get("PassThruReadMsgs");
    pWriteMsgs = (PFN_PassThruWriteMsgs)must_get("PassThruWriteMsgs");
    pStartPeriodicMsg = (PFN_PassThruStartPeriodicMsg)must_get("PassThruStartPeriodicMsg");
    pStopPeriodicMsg = (PFN_PassThruStopPeriodicMsg)must_get("PassThruStopPeriodicMsg");
    pStartMsgFilter = (PFN_PassThruStartMsgFilter)must_get("PassThruStartMsgFilter");
    pStopMsgFilter = (PFN_PassThruStopMsgFilter)must_get("PassThruStopMsgFilter");
    pSetProgrammingVoltage = (PFN_PassThruSetProgrammingVoltage)must_get("PassThruSetProgrammingVoltage");
    pReadVersion = (PFN_PassThruReadVersion)must_get("PassThruReadVersion");
    pGetLastError = (PFN_PassThruGetLastError)must_get("PassThruGetLastError");
    pIoctl = (PFN_PassThruIoctl)must_get("PassThruIoctl");
    pFirmwareUpdate = (PFN_PassThruFirmwareUpdate)must_get("PassThruFirmwareUpdate");
    pReadDetails = (PFN_PassThruReadDetails)must_get("PassThruReadDetails");
    pSetIncomingMsgCallback = (PFN_PassThruSetIncomingMsgCallback)must_get("PassThruSetIncomingMsgCallback");
    pReserved18 = (PFN_Reserved)GetProcAddress(g_real, (LPCSTR)18);
    pReserved19 = (PFN_Reserved)GetProcAddress(g_real, (LPCSTR)19);
    pReserved20 = (PFN_Reserved)GetProcAddress(g_real, (LPCSTR)20);
    pGetNextCarDAQ = (PFN_PassThruGetNextCarDAQ)must_get("PassThruGetNextCarDAQ");
}

BOOL WINAPI DllMain(HINSTANCE inst, DWORD reason, LPVOID reserved) {
    (void)inst;
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(inst);
    } else if (reason == DLL_PROCESS_DETACH) {
        log_line("=== monpj432 MITM unloaded ===");
        if (g_log) fclose(g_log);
        g_real = NULL;
        g_log = NULL;
    }
    return TRUE;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruOpen(void *pName, J2534_ULONG *pDeviceID) {
    J2534_STATUS r;
    load_real();
    log_line("PassThruOpen(pName=%p)", pName);
    if (!pOpen) return ERR_FAILED;
    r = pOpen(pName, pDeviceID);
    log_line("  -> 0x%lX DeviceID=%lu", r, pDeviceID ? *pDeviceID : 0);
    return r;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruClose(J2534_ULONG DeviceID) {
    J2534_STATUS r;
    load_real();
    log_line("PassThruClose(DeviceID=%lu)", DeviceID);
    if (!pClose) return ERR_FAILED;
    r = pClose(DeviceID);
    log_line("  -> 0x%lX", r);
    return r;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruConnect(J2534_ULONG DeviceID, J2534_ULONG ProtocolID, J2534_ULONG Flags, J2534_ULONG BaudRate, J2534_ULONG *pChannelID) {
    J2534_STATUS r;
    load_real();
    log_line("PassThruConnect(DeviceID=%lu ProtocolID=0x%lX(%s) Flags=0x%lX BaudRate=%lu)", DeviceID, ProtocolID, proto_name(ProtocolID), Flags, BaudRate);
    if (!pConnect) return ERR_FAILED;
    r = pConnect(DeviceID, ProtocolID, Flags, BaudRate, pChannelID);
    log_line("  -> 0x%lX ChannelID=%lu", r, pChannelID ? *pChannelID : 0);
    return r;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruDisconnect(J2534_ULONG ChannelID) {
    J2534_STATUS r;
    load_real();
    log_line("PassThruDisconnect(ChannelID=%lu)", ChannelID);
    if (!pDisconnect) return ERR_FAILED;
    r = pDisconnect(ChannelID);
    log_line("  -> 0x%lX", r);
    return r;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruReadMsgs(J2534_ULONG ChannelID, PASSTHRU_MSG *pMsg, J2534_ULONG *pNumMsgs, J2534_ULONG Timeout) {
    J2534_STATUS r;
    J2534_ULONG requested;
    J2534_ULONG i;
    load_real();
    requested = pNumMsgs ? *pNumMsgs : 0;
    log_line("PassThruReadMsgs(ChannelID=%lu requested=%lu Timeout=%lu)", ChannelID, requested, Timeout);
    if (!pReadMsgs) return ERR_FAILED;
    r = pReadMsgs(ChannelID, pMsg, pNumMsgs, Timeout);
    log_line("  -> 0x%lX returned=%lu", r, pNumMsgs ? *pNumMsgs : 0);
    if (pMsg && pNumMsgs) {
        for (i = 0; i < *pNumMsgs; i++) log_msg("  RX", &pMsg[i]);
    }
    return r;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruWriteMsgs(J2534_ULONG ChannelID, PASSTHRU_MSG *pMsg, J2534_ULONG *pNumMsgs, J2534_ULONG Timeout) {
    J2534_STATUS r;
    J2534_ULONG i;
    load_real();
    log_line("PassThruWriteMsgs(ChannelID=%lu NumMsgs=%lu Timeout=%lu)", ChannelID, pNumMsgs ? *pNumMsgs : 0, Timeout);
    if (pMsg && pNumMsgs) {
        for (i = 0; i < *pNumMsgs; i++) log_msg("  TX", &pMsg[i]);
    }
    if (!pWriteMsgs) return ERR_FAILED;
    r = pWriteMsgs(ChannelID, pMsg, pNumMsgs, Timeout);
    log_line("  -> 0x%lX sent=%lu", r, pNumMsgs ? *pNumMsgs : 0);
    return r;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruStartPeriodicMsg(J2534_ULONG ChannelID, PASSTHRU_MSG *pMsg, J2534_ULONG *pMsgID, J2534_ULONG TimeInterval) {
    J2534_STATUS r;
    load_real();
    log_line("PassThruStartPeriodicMsg(ChannelID=%lu TimeInterval=%lu)", ChannelID, TimeInterval);
    log_msg("  Periodic", pMsg);
    if (!pStartPeriodicMsg) return ERR_FAILED;
    r = pStartPeriodicMsg(ChannelID, pMsg, pMsgID, TimeInterval);
    log_line("  -> 0x%lX MsgID=%lu", r, pMsgID ? *pMsgID : 0);
    return r;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruStopPeriodicMsg(J2534_ULONG ChannelID, J2534_ULONG MsgID) {
    J2534_STATUS r;
    load_real();
    log_line("PassThruStopPeriodicMsg(ChannelID=%lu MsgID=%lu)", ChannelID, MsgID);
    if (!pStopPeriodicMsg) return ERR_FAILED;
    r = pStopPeriodicMsg(ChannelID, MsgID);
    log_line("  -> 0x%lX", r);
    return r;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruStartMsgFilter(J2534_ULONG ChannelID, J2534_ULONG FilterType, PASSTHRU_MSG *pMaskMsg, PASSTHRU_MSG *pPatternMsg, PASSTHRU_MSG *pFlowControlMsg, J2534_ULONG *pFilterID) {
    J2534_STATUS r;
    load_real();
    log_line("PassThruStartMsgFilter(ChannelID=%lu FilterType=0x%lX)", ChannelID, FilterType);
    log_msg("  Mask", pMaskMsg);
    log_msg("  Pattern", pPatternMsg);
    log_msg("  FlowControl", pFlowControlMsg);
    if (!pStartMsgFilter) return ERR_FAILED;
    r = pStartMsgFilter(ChannelID, FilterType, pMaskMsg, pPatternMsg, pFlowControlMsg, pFilterID);
    log_line("  -> 0x%lX FilterID=%lu", r, pFilterID ? *pFilterID : 0);
    return r;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruStopMsgFilter(J2534_ULONG ChannelID, J2534_ULONG FilterID) {
    J2534_STATUS r;
    load_real();
    log_line("PassThruStopMsgFilter(ChannelID=%lu FilterID=%lu)", ChannelID, FilterID);
    if (!pStopMsgFilter) return ERR_FAILED;
    r = pStopMsgFilter(ChannelID, FilterID);
    log_line("  -> 0x%lX", r);
    return r;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruSetProgrammingVoltage(J2534_ULONG DeviceID, J2534_ULONG PinNumber, J2534_ULONG Voltage) {
    J2534_STATUS r;
    load_real();
    log_line("PassThruSetProgrammingVoltage(DeviceID=%lu Pin=%lu Voltage=%lu)", DeviceID, PinNumber, Voltage);
    if (!pSetProgrammingVoltage) return ERR_FAILED;
    r = pSetProgrammingVoltage(DeviceID, PinNumber, Voltage);
    log_line("  -> 0x%lX", r);
    return r;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruReadVersion(J2534_ULONG DeviceID, char *pFirmwareVersion, char *pDllVersion, char *pApiVersion) {
    J2534_STATUS r;
    load_real();
    log_line("PassThruReadVersion(DeviceID=%lu)", DeviceID);
    if (!pReadVersion) return ERR_FAILED;
    r = pReadVersion(DeviceID, pFirmwareVersion, pDllVersion, pApiVersion);
    log_line("  -> 0x%lX FW='%s' DLL='%s' API='%s'", r, pFirmwareVersion ? pFirmwareVersion : "", pDllVersion ? pDllVersion : "", pApiVersion ? pApiVersion : "");
    return r;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruGetLastError(char *pErrorDescription) {
    J2534_STATUS r;
    load_real();
    if (!pGetLastError) return ERR_FAILED;
    r = pGetLastError(pErrorDescription);
    log_line("PassThruGetLastError() -> 0x%lX '%s'", r, pErrorDescription ? pErrorDescription : "");
    return r;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruIoctl(J2534_ULONG ChannelID, J2534_ULONG IoctlID, void *pInput, void *pOutput) {
    J2534_STATUS r;
    load_real();
    log_line("PassThruIoctl(ChannelID=%lu IoctlID=0x%lX)", ChannelID, IoctlID);
    if ((IoctlID == SET_CONFIG || IoctlID == GET_CONFIG) && pInput) log_config_list("InputConfig", pInput);
    if (!pIoctl) return ERR_FAILED;
    r = pIoctl(ChannelID, IoctlID, pInput, pOutput);
    log_line("  -> 0x%lX", r);
    if ((IoctlID == SET_CONFIG || IoctlID == GET_CONFIG) && pOutput) log_config_list("OutputConfig", pOutput);
    if (IoctlID == READ_VBATT && pOutput) log_line("  READ_VBATT output=%lu", *(J2534_ULONG *)pOutput);
    return r;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruFirmwareUpdate(J2534_ULONG DeviceID, char *pFirmwareFilename) {
    J2534_STATUS r;
    load_real();
    log_line("PassThruFirmwareUpdate(DeviceID=%lu File=%s)", DeviceID, pFirmwareFilename ? pFirmwareFilename : "(null)");
    if (!pFirmwareUpdate) return ERR_FAILED;
    r = pFirmwareUpdate(DeviceID, pFirmwareFilename);
    log_line("  -> 0x%lX", r);
    return r;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruReadDetails(J2534_ULONG DeviceID, void *pDetails) {
    J2534_STATUS r;
    load_real();
    log_line("PassThruReadDetails(DeviceID=%lu pDetails=%p)", DeviceID, pDetails);
    if (!pReadDetails) return ERR_FAILED;
    r = pReadDetails(DeviceID, pDetails);
    log_line("  -> 0x%lX", r);
    return r;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruSetIncomingMsgCallback(J2534_ULONG ChannelID, void *Callback, void *pUserData) {
    J2534_STATUS r;
    load_real();
    log_line("PassThruSetIncomingMsgCallback(ChannelID=%lu Callback=%p UserData=%p)", ChannelID, Callback, pUserData);
    if (!pSetIncomingMsgCallback) return ERR_FAILED;
    r = pSetIncomingMsgCallback(ChannelID, Callback, pUserData);
    log_line("  -> 0x%lX", r);
    return r;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruReserved18(void) {
    load_real();
    log_line("PassThruReserved18()");
    return pReserved18 ? pReserved18() : ERR_NOT_SUPPORTED;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruReserved19(void) {
    load_real();
    log_line("PassThruReserved19()");
    return pReserved19 ? pReserved19() : ERR_NOT_SUPPORTED;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruReserved20(void) {
    load_real();
    log_line("PassThruReserved20()");
    return pReserved20 ? pReserved20() : ERR_NOT_SUPPORTED;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruGetNextCarDAQ(char *pName, J2534_ULONG *pDeviceID) {
    J2534_STATUS r;
    load_real();
    log_line("PassThruGetNextCarDAQ()");
    if (!pGetNextCarDAQ) return ERR_FAILED;
    r = pGetNextCarDAQ(pName, pDeviceID);
    log_line("  -> 0x%lX Name='%s' DeviceID=%lu", r, pName ? pName : "", pDeviceID ? *pDeviceID : 0);
    return r;
}
