#pragma once

#include <stddef.h>
#include <stdint.h>

// Candidate Discovery 3 CAN signal decoders based on Archive/rediscovery3.dbc
// and the archived LilyGO captures. These are receive-only helpers.
namespace d3 {

static constexpr uint32_t kEngineDataCanId = 0x108CF1F0UL;
static constexpr uint32_t kEasTemperatureCanId = 0x17C404B0UL;

// DBC signal RPM_raw uses the two bytes at payload[5..6]. Archived idle frames
// contain C8 21, i.e. raw 0xC821. The existing DBC comment estimates RPM as
// raw / 64; this is a candidate scale only, awaiting comparison across RPMs.
inline bool decodeEngineRpmCandidate(uint32_t canId, bool isExtended,
                                     const uint8_t *payload, size_t length,
                                     float &rpm) {
  if (!isExtended || canId != kEngineDataCanId || payload == nullptr || length < 7) {
    return false;
  }
  const uint16_t raw = (static_cast<uint16_t>(payload[5]) << 8) | payload[6];
  rpm = static_cast<float>(raw) / 64.0f;
  return true;
}

// The EAS_Temp DBC signal Temp_Value is payload[1]. Its identity and units are
// not established, so return only the raw byte. Do not label this Celsius.
inline bool decodeEasTemperatureRaw(uint32_t canId, bool isExtended,
                                    const uint8_t *payload, size_t length,
                                    uint8_t &rawTemperature) {
  if (!isExtended || canId != kEasTemperatureCanId || payload == nullptr || length < 2) {
    return false;
  }
  rawTemperature = payload[1];
  return true;
}

// Decode Mode 01 positive responses after ISO-TP reassembly. These helpers do
// not send requests and do not determine whether the Discovery 3 supports a PID.
// Response PDUs are [0x41, PID, A, B...].
inline bool decodeObd01Rpm(const uint8_t *pdu, size_t length, float &rpm) {
  if (pdu == nullptr || length < 4 || pdu[0] != 0x41 || pdu[1] != 0x0C) {
    return false;
  }
  const uint16_t raw = (static_cast<uint16_t>(pdu[2]) << 8) | pdu[3];
  rpm = static_cast<float>(raw) / 4.0f;
  return true;
}

inline bool decodeObd01OilTemperatureC(const uint8_t *pdu, size_t length,
                                       int16_t &degreesC) {
  if (pdu == nullptr || length < 3 || pdu[0] != 0x41 || pdu[1] != 0x5C) {
    return false;
  }
  degreesC = static_cast<int16_t>(pdu[2]) - 40;
  return true;
}

inline bool decodeObd01CoolantTemperatureC(const uint8_t *pdu, size_t length,
                                           int16_t &degreesC) {
  if (pdu == nullptr || length < 3 || pdu[0] != 0x41 || pdu[1] != 0x05) {
    return false;
  }
  degreesC = static_cast<int16_t>(pdu[2]) - 40;
  return true;
}

// SDD's SA_Arccalibration_01.dll reads DID F405 through
// ISO14229_ReadDataByIdentifier and subtracts 0x28 from the first data byte.
// This decoder expects the complete, ISO-TP-reassembled UDS response PDU.
inline bool decodeSddF405CoolantTemperatureC(const uint8_t *pdu, size_t length,
                                             int16_t &degreesC) {
  if (pdu == nullptr || length < 4 || pdu[0] != 0x62 ||
      pdu[1] != 0xF4 || pdu[2] != 0x05) {
    return false;
  }
  degreesC = static_cast<int16_t>(pdu[3]) - 40;
  return true;
}

}  // namespace d3
