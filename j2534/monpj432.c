#include "j2534_types.h"

#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include <time.h>

#define DLL_EXPORT __declspec(dllexport)
#define STDCALL __stdcall

static FILE *g_log;
static J2534_ULONG g_device_id = 1;
static J2534_ULONG g_channel_id = 1;
static J2534_ULONG g_protocol_id;
static J2534_ULONG g_flags;
static J2534_ULONG g_baud;
static char g_last_error[80] = "No error";

static void set_last_error(const char *text) {
    strncpy(g_last_error, text, sizeof(g_last_error) - 1);
    g_last_error[sizeof(g_last_error) - 1] = '\0';
}

static void log_open(void) {
    if (g_log) {
        return;
    }
    g_log = fopen("C:\\j2534_proxy_log.txt", "a");
}

static void log_line(const char *fmt, ...) {
    SYSTEMTIME st;
    va_list ap;

    log_open();
    if (!g_log) {
        return;
    }

    GetLocalTime(&st);
    fprintf(
        g_log,
        "%04u-%02u-%02u %02u:%02u:%02u.%03u ",
        st.wYear,
        st.wMonth,
        st.wDay,
        st.wHour,
        st.wMinute,
        st.wSecond,
        st.wMilliseconds
    );
    va_start(ap, fmt);
    vfprintf(g_log, fmt, ap);
    va_end(ap);
    fprintf(g_log, "\n");
    fflush(g_log);
}

static void log_hex(const char *label, const unsigned char *data, J2534_ULONG len) {
    J2534_ULONG i;

    log_open();
    if (!g_log) {
        return;
    }

    fprintf(g_log, "    %s[%lu]:", label, len);
    for (i = 0; i < len; i++) {
        if (i % 16 == 0) {
            fprintf(g_log, "\n      ");
        }
        fprintf(g_log, "%02X ", data[i]);
    }
    fprintf(g_log, "\n");
    fflush(g_log);
}

BOOL WINAPI DllMain(HINSTANCE inst, DWORD reason, LPVOID reserved) {
    (void)inst;
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        log_line("=== monpj432 J2534 proxy loaded ===");
    } else if (reason == DLL_PROCESS_DETACH) {
        log_line("=== monpj432 J2534 proxy unloaded ===");
        if (g_log) {
            fclose(g_log);
            g_log = NULL;
        }
    }
    return TRUE;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruOpen(void *pName, J2534_ULONG *pDeviceID) {
    log_line("PassThruOpen(pName=%p)", pName);
    if (!pDeviceID) {
        set_last_error("PassThruOpen null pDeviceID");
        return ERR_NULL_PARAMETER;
    }
    *pDeviceID = g_device_id;
    set_last_error("No error");
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruClose(J2534_ULONG DeviceID) {
    log_line("PassThruClose(DeviceID=%lu)", DeviceID);
    set_last_error("No error");
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruConnect(
    J2534_ULONG DeviceID,
    J2534_ULONG ProtocolID,
    J2534_ULONG Flags,
    J2534_ULONG BaudRate,
    J2534_ULONG *pChannelID
) {
    log_line(
        "PassThruConnect(DeviceID=%lu ProtocolID=0x%lX Flags=0x%lX BaudRate=%lu)",
        DeviceID,
        ProtocolID,
        Flags,
        BaudRate
    );
    if (!pChannelID) {
        set_last_error("PassThruConnect null pChannelID");
        return ERR_NULL_PARAMETER;
    }
    g_protocol_id = ProtocolID;
    g_flags = Flags;
    g_baud = BaudRate;
    *pChannelID = g_channel_id;
    set_last_error("No error");
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruDisconnect(J2534_ULONG ChannelID) {
    log_line("PassThruDisconnect(ChannelID=%lu)", ChannelID);
    set_last_error("No error");
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruReadMsgs(
    J2534_ULONG ChannelID,
    PASSTHRU_MSG *pMsg,
    J2534_ULONG *pNumMsgs,
    J2534_ULONG Timeout
) {
    (void)pMsg;
    log_line(
        "PassThruReadMsgs(ChannelID=%lu requested=%lu Timeout=%lu) -> ERR_BUFFER_EMPTY",
        ChannelID,
        pNumMsgs ? *pNumMsgs : 0,
        Timeout
    );
    if (pNumMsgs) {
        *pNumMsgs = 0;
    }
    set_last_error("Receive buffer empty");
    Sleep(Timeout < 50 ? Timeout : 50);
    return ERR_BUFFER_EMPTY;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruWriteMsgs(
    J2534_ULONG ChannelID,
    PASSTHRU_MSG *pMsg,
    J2534_ULONG *pNumMsgs,
    J2534_ULONG Timeout
) {
    J2534_ULONG count;
    J2534_ULONG i;

    if (!pMsg || !pNumMsgs) {
        set_last_error("PassThruWriteMsgs null pointer");
        return ERR_NULL_PARAMETER;
    }

    count = *pNumMsgs;
    log_line(
        "PassThruWriteMsgs(ChannelID=%lu NumMsgs=%lu Timeout=%lu)",
        ChannelID,
        count,
        Timeout
    );
    for (i = 0; i < count; i++) {
        log_line(
            "  msg[%lu] ProtocolID=0x%lX RxStatus=0x%lX TxFlags=0x%lX Timestamp=%lu DataSize=%lu ExtraDataIndex=%lu",
            i,
            pMsg[i].ProtocolID,
            pMsg[i].RxStatus,
            pMsg[i].TxFlags,
            pMsg[i].Timestamp,
            pMsg[i].DataSize,
            pMsg[i].ExtraDataIndex
        );
        if (pMsg[i].DataSize <= J2534_MAX_MSG_SIZE) {
            log_hex("Data", pMsg[i].Data, pMsg[i].DataSize);
        } else {
            log_line("    DataSize too large, not dumping");
        }
    }

    set_last_error("No error");
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruStartPeriodicMsg(
    J2534_ULONG ChannelID,
    PASSTHRU_MSG *pMsg,
    J2534_ULONG *pMsgID,
    J2534_ULONG TimeInterval
) {
    log_line("PassThruStartPeriodicMsg(ChannelID=%lu TimeInterval=%lu)", ChannelID, TimeInterval);
    if (pMsg && pMsg->DataSize <= J2534_MAX_MSG_SIZE) {
        log_hex("PeriodicData", pMsg->Data, pMsg->DataSize);
    }
    if (pMsgID) {
        *pMsgID = 1;
    }
    set_last_error("No error");
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruStopPeriodicMsg(J2534_ULONG ChannelID, J2534_ULONG MsgID) {
    log_line("PassThruStopPeriodicMsg(ChannelID=%lu MsgID=%lu)", ChannelID, MsgID);
    set_last_error("No error");
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruStartMsgFilter(
    J2534_ULONG ChannelID,
    J2534_ULONG FilterType,
    PASSTHRU_MSG *pMaskMsg,
    PASSTHRU_MSG *pPatternMsg,
    PASSTHRU_MSG *pFlowControlMsg,
    J2534_ULONG *pFilterID
) {
    log_line("PassThruStartMsgFilter(ChannelID=%lu FilterType=0x%lX)", ChannelID, FilterType);
    if (pMaskMsg) log_hex("Mask", pMaskMsg->Data, pMaskMsg->DataSize);
    if (pPatternMsg) log_hex("Pattern", pPatternMsg->Data, pPatternMsg->DataSize);
    if (pFlowControlMsg) log_hex("FlowControl", pFlowControlMsg->Data, pFlowControlMsg->DataSize);
    if (pFilterID) {
        *pFilterID = 1;
    }
    set_last_error("No error");
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruStopMsgFilter(J2534_ULONG ChannelID, J2534_ULONG FilterID) {
    log_line("PassThruStopMsgFilter(ChannelID=%lu FilterID=%lu)", ChannelID, FilterID);
    set_last_error("No error");
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruSetProgrammingVoltage(
    J2534_ULONG DeviceID,
    J2534_ULONG PinNumber,
    J2534_ULONG Voltage
) {
    log_line("PassThruSetProgrammingVoltage(DeviceID=%lu Pin=%lu Voltage=%lu)", DeviceID, PinNumber, Voltage);
    set_last_error("No error");
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruReadVersion(
    J2534_ULONG DeviceID,
    char *pFirmwareVersion,
    char *pDllVersion,
    char *pApiVersion
) {
    log_line("PassThruReadVersion(DeviceID=%lu)", DeviceID);
    if (pFirmwareVersion) strcpy(pFirmwareVersion, "1.00.000");
    if (pDllVersion) strcpy(pDllVersion, "1.00.000");
    if (pApiVersion) strcpy(pApiVersion, "04.04");
    set_last_error("No error");
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruGetLastError(char *pErrorDescription) {
    log_line("PassThruGetLastError()");
    if (!pErrorDescription) {
        return ERR_NULL_PARAMETER;
    }
    strcpy(pErrorDescription, g_last_error);
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruIoctl(
    J2534_ULONG ChannelID,
    J2534_ULONG IoctlID,
    void *pInput,
    void *pOutput
) {
    (void)pOutput;
    log_line("PassThruIoctl(ChannelID=%lu IoctlID=0x%lX)", ChannelID, IoctlID);
    if ((IoctlID == SET_CONFIG || IoctlID == GET_CONFIG) && pInput) {
        SCONFIG_LIST *list = (SCONFIG_LIST *)pInput;
        J2534_ULONG i;
        log_line("  SCONFIG_LIST NumOfParams=%lu", list->NumOfParams);
        for (i = 0; i < list->NumOfParams; i++) {
            log_line("    Param=0x%lX Value=0x%lX", list->ConfigPtr[i].Parameter, list->ConfigPtr[i].Value);
        }
    }
    set_last_error("No error");
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruFirmwareUpdate(J2534_ULONG DeviceID, char *pFirmwareFilename) {
    log_line("PassThruFirmwareUpdate(DeviceID=%lu File=%s)", DeviceID, pFirmwareFilename ? pFirmwareFilename : "(null)");
    set_last_error("Not supported");
    return ERR_NOT_SUPPORTED;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruReadDetails(J2534_ULONG DeviceID, void *pDetails) {
    log_line("PassThruReadDetails(DeviceID=%lu pDetails=%p)", DeviceID, pDetails);
    set_last_error("No error");
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruSetIncomingMsgCallback(
    J2534_ULONG ChannelID,
    void *Callback,
    void *pUserData
) {
    log_line("PassThruSetIncomingMsgCallback(ChannelID=%lu Callback=%p UserData=%p)", ChannelID, Callback, pUserData);
    set_last_error("No error");
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruGetNextCarDAQ(char *pName, J2534_ULONG *pDeviceID) {
    log_line("PassThruGetNextCarDAQ()");
    if (pName) {
        strcpy(pName, "J2534 Proxy");
    }
    if (pDeviceID) {
        *pDeviceID = g_device_id;
    }
    set_last_error("No error");
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruReserved18(void) {
    log_line("PassThruReserved18()");
    return ERR_NOT_SUPPORTED;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruReserved19(void) {
    log_line("PassThruReserved19()");
    return ERR_NOT_SUPPORTED;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruReserved20(void) {
    log_line("PassThruReserved20()");
    return ERR_NOT_SUPPORTED;
}
