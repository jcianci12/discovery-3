#include "j2534_types.h"

#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define DLL_EXPORT __declspec(dllexport)
#define STDCALL __stdcall

#define QUEUE_CAPACITY 256
#define LINE_CAPACITY 512

static FILE *g_log;
static HANDLE g_serial = INVALID_HANDLE_VALUE;
static HANDLE g_rx_thread = NULL;
static volatile LONG g_running = 0;
static CRITICAL_SECTION g_lock;
static int g_lock_ready = 0;

static J2534_ULONG g_device_id = 1;
static J2534_ULONG g_channel_id = 1;
static J2534_ULONG g_protocol_id = ISO15765;
static J2534_ULONG g_flags = CAN_29BIT_ID;
static J2534_ULONG g_baud = 500000;
static J2534_ULONG g_tx_can_id = 0x18DA2B33;
static J2534_ULONG g_rx_can_id = 0x18DA332B;
static char g_last_error[96] = "No error";

static PASSTHRU_MSG g_queue[QUEUE_CAPACITY];
static int g_q_head = 0;
static int g_q_tail = 0;
static int g_q_count = 0;

static unsigned char g_isotp_buf[4096];
static unsigned int g_isotp_total = 0;
static unsigned int g_isotp_len = 0;
static int g_isotp_active = 0;

static void set_last_error_text(const char *text) {
    strncpy(g_last_error, text, sizeof(g_last_error) - 1);
    g_last_error[sizeof(g_last_error) - 1] = '\0';
}

static void log_open(void) {
    if (g_log) return;
    g_log = fopen("C:\\j2534_lilygo_log.txt", "a");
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
    if (!g_log) return;
    fprintf(g_log, "    %s[%lu]:", label, len);
    for (i = 0; i < len; i++) {
        if (i % 16 == 0) fprintf(g_log, "\n      ");
        fprintf(g_log, "%02X ", data[i]);
    }
    fprintf(g_log, "\n");
    fflush(g_log);
}

static J2534_ULONG now_ms(void) {
    return GetTickCount();
}

static void queue_msg(J2534_ULONG can_id, const unsigned char *payload, J2534_ULONG payload_len) {
    PASSTHRU_MSG msg;
    if (payload_len + 4 > J2534_MAX_MSG_SIZE) return;

    memset(&msg, 0, sizeof(msg));
    msg.ProtocolID = ISO15765;
    msg.RxStatus = RX_MSG_TYPE;
    msg.TxFlags = (can_id > 0x7FF) ? CAN_29BIT_ID : 0;
    msg.Timestamp = now_ms();
    msg.DataSize = payload_len + 4;
    msg.ExtraDataIndex = msg.DataSize;
    msg.Data[0] = (unsigned char)((can_id >> 24) & 0xFF);
    msg.Data[1] = (unsigned char)((can_id >> 16) & 0xFF);
    msg.Data[2] = (unsigned char)((can_id >> 8) & 0xFF);
    msg.Data[3] = (unsigned char)(can_id & 0xFF);
    memcpy(msg.Data + 4, payload, payload_len);

    EnterCriticalSection(&g_lock);
    if (g_q_count < QUEUE_CAPACITY) {
        g_queue[g_q_tail] = msg;
        g_q_tail = (g_q_tail + 1) % QUEUE_CAPACITY;
        g_q_count++;
    } else {
        log_line("RX queue full, dropping message");
    }
    LeaveCriticalSection(&g_lock);
}

static int pop_msg(PASSTHRU_MSG *out) {
    int ok = 0;
    EnterCriticalSection(&g_lock);
    if (g_q_count > 0) {
        *out = g_queue[g_q_head];
        g_q_head = (g_q_head + 1) % QUEUE_CAPACITY;
        g_q_count--;
        ok = 1;
    }
    LeaveCriticalSection(&g_lock);
    return ok;
}

static int serial_write_text(const char *text) {
    DWORD written = 0;
    if (g_serial == INVALID_HANDLE_VALUE) return 0;
    return WriteFile(g_serial, text, (DWORD)strlen(text), &written, NULL) && written == strlen(text);
}

static void lilygo_cmd(const char *cmd) {
    char line[256];
    snprintf(line, sizeof(line), "%s\n", cmd);
    log_line("LILYGO >> %s", cmd);
    serial_write_text(line);
    Sleep(80);
}

static int open_serial(void) {
    char device[64];
    const char *port = getenv("LILYGO_COM");
    DCB dcb;
    COMMTIMEOUTS timeouts;

    if (g_serial != INVALID_HANDLE_VALUE) return 1;
    if (!port || !port[0]) port = "COM23";
    snprintf(device, sizeof(device), "\\\\.\\%s", port);

    g_serial = CreateFileA(device, GENERIC_READ | GENERIC_WRITE, 0, NULL, OPEN_EXISTING, 0, NULL);
    if (g_serial == INVALID_HANDLE_VALUE) {
        log_line("CreateFile(%s) failed gle=%lu", device, GetLastError());
        set_last_error_text("Could not open LilyGO serial port");
        return 0;
    }

    memset(&dcb, 0, sizeof(dcb));
    dcb.DCBlength = sizeof(dcb);
    if (!GetCommState(g_serial, &dcb)) return 0;
    dcb.BaudRate = CBR_115200;
    dcb.ByteSize = 8;
    dcb.Parity = NOPARITY;
    dcb.StopBits = ONESTOPBIT;
    dcb.fDtrControl = DTR_CONTROL_DISABLE;
    dcb.fRtsControl = RTS_CONTROL_DISABLE;
    if (!SetCommState(g_serial, &dcb)) {
        log_line("SetCommState failed gle=%lu", GetLastError());
        set_last_error_text("Could not configure LilyGO serial port");
        return 0;
    }

    memset(&timeouts, 0, sizeof(timeouts));
    timeouts.ReadIntervalTimeout = 20;
    timeouts.ReadTotalTimeoutConstant = 20;
    timeouts.ReadTotalTimeoutMultiplier = 1;
    timeouts.WriteTotalTimeoutConstant = 1000;
    SetCommTimeouts(g_serial, &timeouts);
    PurgeComm(g_serial, PURGE_RXCLEAR | PURGE_TXCLEAR);

    lilygo_cmd("mode normal");
    lilygo_cmd("pins 27 26");
    lilygo_cmd("speed 500");
    lilygo_cmd("start");
    return 1;
}

static void close_serial(void) {
    if (g_serial != INVALID_HANDLE_VALUE) {
        CloseHandle(g_serial);
        g_serial = INVALID_HANDLE_VALUE;
    }
}

static void send_can_frame(J2534_ULONG can_id, const unsigned char *data, int dlc) {
    char cmd[256];
    char *p = cmd;
    int i;
    p += snprintf(p, sizeof(cmd), "tx %lX", can_id);
    for (i = 0; i < dlc && i < 8; i++) {
        p += snprintf(p, sizeof(cmd) - (p - cmd), " %02X", data[i]);
    }
    lilygo_cmd(cmd);
}

static void send_flow_control(void) {
    unsigned char fc[8] = {0x30, 0x00, 0x00, 0xAA, 0xAA, 0xAA, 0xAA, 0xAA};
    send_can_frame(g_tx_can_id, fc, 8);
}

static void handle_can_frame(J2534_ULONG can_id, int extended, const unsigned char *data, int dlc) {
    unsigned char pci;
    unsigned int total;
    (void)extended;

    if (dlc <= 0) return;
    if (can_id != g_rx_can_id) {
        return;
    }

    pci = data[0] & 0xF0;
    if (pci == 0x00) {
        unsigned int len = data[0] & 0x0F;
        if (len <= 7 && len + 1 <= (unsigned int)dlc) {
            queue_msg(can_id, data + 1, len);
            log_line("ISO-TP SF queued CAN=0x%lX len=%u", can_id, len);
        }
    } else if (pci == 0x10 && dlc >= 2) {
        total = ((data[0] & 0x0F) << 8) | data[1];
        if (total > sizeof(g_isotp_buf)) {
            g_isotp_active = 0;
            return;
        }
        g_isotp_total = total;
        g_isotp_len = (dlc - 2);
        memcpy(g_isotp_buf, data + 2, g_isotp_len);
        g_isotp_active = 1;
        send_flow_control();
    } else if (pci == 0x20 && g_isotp_active) {
        unsigned int chunk = dlc - 1;
        if (g_isotp_len + chunk > sizeof(g_isotp_buf)) {
            g_isotp_active = 0;
            return;
        }
        memcpy(g_isotp_buf + g_isotp_len, data + 1, chunk);
        g_isotp_len += chunk;
        if (g_isotp_len >= g_isotp_total) {
            queue_msg(can_id, g_isotp_buf, g_isotp_total);
            log_line("ISO-TP MF queued CAN=0x%lX len=%u", can_id, g_isotp_total);
            g_isotp_active = 0;
        }
    }
}

static int parse_hex_byte(const char *s, unsigned char *out) {
    char *end = NULL;
    long v = strtol(s, &end, 16);
    if (end == s || v < 0 || v > 255) return 0;
    *out = (unsigned char)v;
    return 1;
}

static void parse_lilygo_line(char *line) {
    char *idp;
    char *dlcp;
    char *datap;
    char *extp;
    J2534_ULONG can_id;
    int dlc;
    unsigned char bytes[8];
    int i;
    char *tok;

    log_line("LILYGO << %s", line);
    idp = strstr(line, "ID=0x");
    dlcp = strstr(line, "DLC=");
    datap = strstr(line, "DATA=");
    if (!idp || !dlcp || !datap) return;

    can_id = strtoul(idp + 5, NULL, 16);
    dlc = atoi(dlcp + 4);
    if (dlc < 0 || dlc > 8) return;
    extp = strstr(line, " EXT");

    tok = strtok(datap + 5, " \r\n\t");
    for (i = 0; i < dlc; i++) {
        if (!tok || !parse_hex_byte(tok, &bytes[i])) return;
        tok = strtok(NULL, " \r\n\t");
    }
    handle_can_frame(can_id, extp != NULL, bytes, dlc);
}

static DWORD WINAPI rx_thread_proc(LPVOID unused) {
    char ch;
    char line[LINE_CAPACITY];
    int pos = 0;
    DWORD got = 0;
    (void)unused;

    while (InterlockedCompareExchange(&g_running, 1, 1)) {
        if (g_serial == INVALID_HANDLE_VALUE) {
            Sleep(20);
            continue;
        }
        if (ReadFile(g_serial, &ch, 1, &got, NULL) && got == 1) {
            if (ch == '\n' || ch == '\r') {
                if (pos > 0) {
                    line[pos] = '\0';
                    parse_lilygo_line(line);
                    pos = 0;
                }
            } else if (pos < LINE_CAPACITY - 1) {
                line[pos++] = ch;
            }
        } else {
            Sleep(5);
        }
    }
    return 0;
}

static void start_rx_thread(void) {
    if (g_rx_thread) return;
    InterlockedExchange(&g_running, 1);
    g_rx_thread = CreateThread(NULL, 0, rx_thread_proc, NULL, 0, NULL);
}

static void stop_rx_thread(void) {
    InterlockedExchange(&g_running, 0);
    if (g_rx_thread) {
        WaitForSingleObject(g_rx_thread, 1000);
        CloseHandle(g_rx_thread);
        g_rx_thread = NULL;
    }
}

static J2534_ULONG read_can_id_from_msg(const PASSTHRU_MSG *msg, int *offset) {
    J2534_ULONG id;
    *offset = 0;
    if (msg->DataSize >= 5) {
        id = ((J2534_ULONG)msg->Data[0] << 24) |
             ((J2534_ULONG)msg->Data[1] << 16) |
             ((J2534_ULONG)msg->Data[2] << 8) |
             (J2534_ULONG)msg->Data[3];
        if (id <= 0x1FFFFFFF) {
            *offset = 4;
            return id;
        }
    }
    return g_tx_can_id;
}

static void send_isotp_payload(J2534_ULONG can_id, const unsigned char *payload, int len) {
    unsigned char frame[8];
    int offset;
    int seq;
    int chunk;

    if (len <= 7) {
        memset(frame, 0xAA, sizeof(frame));
        frame[0] = (unsigned char)len;
        memcpy(frame + 1, payload, len);
        send_can_frame(can_id, frame, 8);
        return;
    }

    memset(frame, 0xAA, sizeof(frame));
    frame[0] = (unsigned char)(0x10 | ((len >> 8) & 0x0F));
    frame[1] = (unsigned char)(len & 0xFF);
    memcpy(frame + 2, payload, 6);
    send_can_frame(can_id, frame, 8);
    Sleep(20);

    offset = 6;
    seq = 1;
    while (offset < len) {
        memset(frame, 0xAA, sizeof(frame));
        frame[0] = (unsigned char)(0x20 | (seq & 0x0F));
        chunk = len - offset;
        if (chunk > 7) chunk = 7;
        memcpy(frame + 1, payload + offset, chunk);
        send_can_frame(can_id, frame, 8);
        offset += chunk;
        seq = (seq + 1) & 0x0F;
        Sleep(10);
    }
}

BOOL WINAPI DllMain(HINSTANCE inst, DWORD reason, LPVOID reserved) {
    (void)inst;
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        InitializeCriticalSection(&g_lock);
        g_lock_ready = 1;
        log_line("=== monpj432 LilyGO J2534 bridge loaded ===");
    } else if (reason == DLL_PROCESS_DETACH) {
        log_line("=== monpj432 LilyGO J2534 bridge unloaded ===");
        stop_rx_thread();
        close_serial();
        if (g_lock_ready) DeleteCriticalSection(&g_lock);
        if (g_log) {
            fclose(g_log);
            g_log = NULL;
        }
    }
    return TRUE;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruOpen(void *pName, J2534_ULONG *pDeviceID) {
    (void)pName;
    log_line("PassThruOpen()");
    if (!pDeviceID) return ERR_NULL_PARAMETER;
    if (!open_serial()) return ERR_DEVICE_NOT_CONNECTED;
    start_rx_thread();
    *pDeviceID = g_device_id;
    set_last_error_text("No error");
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruClose(J2534_ULONG DeviceID) {
    log_line("PassThruClose(DeviceID=%lu)", DeviceID);
    stop_rx_thread();
    close_serial();
    set_last_error_text("No error");
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruConnect(J2534_ULONG DeviceID, J2534_ULONG ProtocolID,
                                               J2534_ULONG Flags, J2534_ULONG BaudRate,
                                               J2534_ULONG *pChannelID) {
    log_line("PassThruConnect(DeviceID=%lu ProtocolID=0x%lX Flags=0x%lX BaudRate=%lu)",
             DeviceID, ProtocolID, Flags, BaudRate);
    if (!pChannelID) return ERR_NULL_PARAMETER;
    g_protocol_id = ProtocolID;
    g_flags = Flags;
    g_baud = BaudRate;
    *pChannelID = g_channel_id;
    set_last_error_text("No error");
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruDisconnect(J2534_ULONG ChannelID) {
    log_line("PassThruDisconnect(ChannelID=%lu)", ChannelID);
    set_last_error_text("No error");
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruReadMsgs(J2534_ULONG ChannelID, PASSTHRU_MSG *pMsg,
                                                J2534_ULONG *pNumMsgs, J2534_ULONG Timeout) {
    J2534_ULONG wanted;
    J2534_ULONG got = 0;
    DWORD start;

    if (!pMsg || !pNumMsgs) return ERR_NULL_PARAMETER;
    wanted = *pNumMsgs;
    start = GetTickCount();
    while (got < wanted) {
        if (pop_msg(&pMsg[got])) {
            got++;
            continue;
        }
        if (Timeout == 0 || GetTickCount() - start >= Timeout) break;
        Sleep(5);
    }
    *pNumMsgs = got;
    if (got == 0) {
        set_last_error_text("Receive buffer empty");
        return ERR_BUFFER_EMPTY;
    }
    log_line("PassThruReadMsgs(ChannelID=%lu requested=%lu returned=%lu)", ChannelID, wanted, got);
    set_last_error_text("No error");
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruWriteMsgs(J2534_ULONG ChannelID, PASSTHRU_MSG *pMsg,
                                                 J2534_ULONG *pNumMsgs, J2534_ULONG Timeout) {
    J2534_ULONG i;
    J2534_ULONG count;
    (void)Timeout;

    if (!pMsg || !pNumMsgs) return ERR_NULL_PARAMETER;
    count = *pNumMsgs;
    log_line("PassThruWriteMsgs(ChannelID=%lu NumMsgs=%lu Timeout=%lu)", ChannelID, count, Timeout);
    for (i = 0; i < count; i++) {
        int offset = 0;
        J2534_ULONG can_id = read_can_id_from_msg(&pMsg[i], &offset);
        int payload_len = (int)pMsg[i].DataSize - offset;
        log_line("  msg[%lu] ProtocolID=0x%lX TxFlags=0x%lX CAN=0x%lX payload_len=%d",
                 i, pMsg[i].ProtocolID, pMsg[i].TxFlags, can_id, payload_len);
        log_hex("Data", pMsg[i].Data, pMsg[i].DataSize);
        if (payload_len > 0) {
            send_isotp_payload(can_id, pMsg[i].Data + offset, payload_len);
        }
    }
    set_last_error_text("No error");
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruStartPeriodicMsg(J2534_ULONG ChannelID, PASSTHRU_MSG *pMsg,
                                                        J2534_ULONG *pMsgID, J2534_ULONG TimeInterval) {
    log_line("PassThruStartPeriodicMsg(ChannelID=%lu TimeInterval=%lu)", ChannelID, TimeInterval);
    if (pMsg) log_hex("PeriodicData", pMsg->Data, pMsg->DataSize);
    if (pMsgID) *pMsgID = 1;
    set_last_error_text("No error");
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruStopPeriodicMsg(J2534_ULONG ChannelID, J2534_ULONG MsgID) {
    log_line("PassThruStopPeriodicMsg(ChannelID=%lu MsgID=%lu)", ChannelID, MsgID);
    set_last_error_text("No error");
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruStartMsgFilter(J2534_ULONG ChannelID, J2534_ULONG FilterType,
                                                      PASSTHRU_MSG *pMaskMsg, PASSTHRU_MSG *pPatternMsg,
                                                      PASSTHRU_MSG *pFlowControlMsg, J2534_ULONG *pFilterID) {
    int off;
    (void)pMaskMsg;
    log_line("PassThruStartMsgFilter(ChannelID=%lu FilterType=0x%lX)", ChannelID, FilterType);
    if (pPatternMsg && pPatternMsg->DataSize >= 4) {
        g_rx_can_id = read_can_id_from_msg(pPatternMsg, &off);
        log_line("  RX CAN filter set to 0x%lX", g_rx_can_id);
    }
    if (pFlowControlMsg && pFlowControlMsg->DataSize >= 4) {
        g_tx_can_id = read_can_id_from_msg(pFlowControlMsg, &off);
        log_line("  Flow-control/TX CAN set to 0x%lX", g_tx_can_id);
    }
    if (pFilterID) *pFilterID = 1;
    set_last_error_text("No error");
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruStopMsgFilter(J2534_ULONG ChannelID, J2534_ULONG FilterID) {
    log_line("PassThruStopMsgFilter(ChannelID=%lu FilterID=%lu)", ChannelID, FilterID);
    set_last_error_text("No error");
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruSetProgrammingVoltage(J2534_ULONG DeviceID, J2534_ULONG PinNumber,
                                                             J2534_ULONG Voltage) {
    log_line("PassThruSetProgrammingVoltage(DeviceID=%lu Pin=%lu Voltage=%lu)", DeviceID, PinNumber, Voltage);
    set_last_error_text("No error");
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruReadVersion(J2534_ULONG DeviceID, char *pFirmwareVersion,
                                                   char *pDllVersion, char *pApiVersion) {
    log_line("PassThruReadVersion(DeviceID=%lu)", DeviceID);
    if (pFirmwareVersion) strcpy(pFirmwareVersion, "LILYGO-1.0");
    if (pDllVersion) strcpy(pDllVersion, "LILYGO-J2534-0.1");
    if (pApiVersion) strcpy(pApiVersion, "04.04");
    set_last_error_text("No error");
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruGetLastError(char *pErrorDescription) {
    if (!pErrorDescription) return ERR_NULL_PARAMETER;
    strcpy(pErrorDescription, g_last_error);
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruIoctl(J2534_ULONG ChannelID, J2534_ULONG IoctlID,
                                             void *pInput, void *pOutput) {
    (void)pOutput;
    log_line("PassThruIoctl(ChannelID=%lu IoctlID=0x%lX)", ChannelID, IoctlID);
    if ((IoctlID == CLEAR_RX_BUFFER || IoctlID == CLEAR_MSG_FILTERS) && g_lock_ready) {
        EnterCriticalSection(&g_lock);
        g_q_head = g_q_tail = g_q_count = 0;
        LeaveCriticalSection(&g_lock);
    }
    if ((IoctlID == SET_CONFIG || IoctlID == GET_CONFIG) && pInput) {
        SCONFIG_LIST *list = (SCONFIG_LIST *)pInput;
        J2534_ULONG i;
        log_line("  SCONFIG_LIST NumOfParams=%lu", list->NumOfParams);
        for (i = 0; i < list->NumOfParams; i++) {
            log_line("    Param=0x%lX Value=0x%lX", list->ConfigPtr[i].Parameter, list->ConfigPtr[i].Value);
        }
    }
    set_last_error_text("No error");
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruFirmwareUpdate(J2534_ULONG DeviceID, char *pFirmwareFilename) {
    log_line("PassThruFirmwareUpdate(DeviceID=%lu File=%s)", DeviceID, pFirmwareFilename ? pFirmwareFilename : "(null)");
    set_last_error_text("Not supported");
    return ERR_NOT_SUPPORTED;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruReadDetails(J2534_ULONG DeviceID, void *pDetails) {
    log_line("PassThruReadDetails(DeviceID=%lu pDetails=%p)", DeviceID, pDetails);
    set_last_error_text("No error");
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruSetIncomingMsgCallback(J2534_ULONG ChannelID, void *Callback, void *pUserData) {
    log_line("PassThruSetIncomingMsgCallback(ChannelID=%lu Callback=%p UserData=%p)", ChannelID, Callback, pUserData);
    set_last_error_text("No error");
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruGetNextCarDAQ(char *pName, J2534_ULONG *pDeviceID) {
    log_line("PassThruGetNextCarDAQ()");
    if (pName) strcpy(pName, "LilyGO J2534 Bridge");
    if (pDeviceID) *pDeviceID = g_device_id;
    set_last_error_text("No error");
    return STATUS_NOERROR;
}

DLL_EXPORT J2534_STATUS STDCALL PassThruReserved18(void) { return ERR_NOT_SUPPORTED; }
DLL_EXPORT J2534_STATUS STDCALL PassThruReserved19(void) { return ERR_NOT_SUPPORTED; }
DLL_EXPORT J2534_STATUS STDCALL PassThruReserved20(void) { return ERR_NOT_SUPPORTED; }
