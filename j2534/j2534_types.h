#ifndef J2534_TYPES_H
#define J2534_TYPES_H

#include <windows.h>

#define J2534_MAX_MSG_SIZE 4128

typedef unsigned long J2534_ULONG;
typedef long J2534_STATUS;

typedef struct {
    J2534_ULONG ProtocolID;
    J2534_ULONG RxStatus;
    J2534_ULONG TxFlags;
    J2534_ULONG Timestamp;
    J2534_ULONG DataSize;
    J2534_ULONG ExtraDataIndex;
    unsigned char Data[J2534_MAX_MSG_SIZE];
} PASSTHRU_MSG;

typedef struct {
    J2534_ULONG Parameter;
    J2534_ULONG Value;
} SCONFIG;

typedef struct {
    J2534_ULONG NumOfParams;
    SCONFIG *ConfigPtr;
} SCONFIG_LIST;

typedef struct {
    J2534_ULONG NumOfBytes;
    unsigned char *BytePtr;
} SBYTE_ARRAY;

#define STATUS_NOERROR 0x00
#define ERR_NOT_SUPPORTED 0x01
#define ERR_INVALID_DEVICE_ID 0x02
#define ERR_INVALID_CHANNEL_ID 0x03
#define ERR_NULL_PARAMETER 0x04
#define ERR_FAILED 0x07
#define ERR_DEVICE_NOT_CONNECTED 0x08
#define ERR_TIMEOUT 0x09
#define ERR_INVALID_MSG 0x13
#define ERR_BUFFER_EMPTY 0x10

#define J1850VPW 0x01
#define J1850PWM 0x02
#define ISO9141 0x03
#define ISO14230 0x04
#define CAN 0x05
#define ISO15765 0x06
#define J1939 0x0B

#define TX_MSG_TYPE 0x0001
#define RX_MSG_TYPE 0x0000
#define ISO15765_FRAME_PAD 0x40
#define CAN_29BIT_ID 0x100

#define SET_CONFIG 0x01
#define GET_CONFIG 0x02
#define READ_VBATT 0x03
#define CLEAR_TX_BUFFER 0x07
#define CLEAR_RX_BUFFER 0x08
#define CLEAR_PERIODIC_MSGS 0x09
#define CLEAR_MSG_FILTERS 0x0A
#define CLEAR_FUNCT_MSG_LOOKUP_TABLE 0x0B
#define ADD_TO_FUNCT_MSG_LOOKUP_TABLE 0x0C
#define DELETE_FROM_FUNCT_MSG_LOOKUP_TABLE 0x0D

#endif
