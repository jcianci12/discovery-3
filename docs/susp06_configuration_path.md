Suspension 06 vehicle and module configuration path
==================================================

Ghidra project: ghidra_project/SecurityReview06
Program: extracted/SA_SuspCalib_06.dll (PE32 x86)

Observed call chain
-------------------
1. MainRoutine at 0x10004FE0 constructs the string "ADCM_SYSTEM_A" and calls
   FUN_10007590. After the connect call it requests security with
   FUN_10007BC0(channel, 0x171, 0x20, 2).
2. FUN_10007590 is the common CSADefine_02::Connect routine. It calls
   FUN_10007010 to select a platform XML name using the vehicle and model year,
   then FUN_1000A540/FUN_10008FA0 to populate module properties.
3. FUN_10007ED0 calls GetRuntimePath, trims seven characters from its result,
   and appends the `XML` subdirectory. FUN_10007010 logs the module-platform
   file as `<base>\<platform>.xml`. It contains separate model/year rewrites,
   including L319 + MY10 -> L319_201000 and X150 + MY10 -> X150_201000, as well
   as X351_201300. The
   imported runtime-path provider is absent from this extraction, so the full
   resolved path is not available.
4. FUN_1000CA70 parses the selected XML with MSXML DOMDocument.4.0 and
   CXMLCrypt::Load. It
   selects //network_architecture//network, then reads network/protocol,
   CAN rate/identifier, and addressing/can_iso15765/normal_fixed/can_id_prefix
   properties. FUN_10007590 logs diagnostic/programming addresses as coming
   "from xml" and passes the diagnostic address plus 8 to
   ISO14229_Connect_11_NORM_PHYS when the identifier size is not 29-bit.

What this establishes
---------------------
The Suspension 06 plugin is configuration-driven. The address and network
parameters cannot be recovered from the DLL call site alone; they depend on
the vehicle/model-year context and XML files in the runtime XML directory,
which are absent from this extraction. The `ADCM_SYSTEM_A` module key is not
sufficient to assign a specific physical ECU or vehicle platform without
those records.

Security XML cross-reference
----------------------------
The available Security .exml has a group `Index="58" Title="X150_ADCM"` with
`ProgDataRef="DC0044"` and `DiagDataRef="DC0049"`. Those constants are:

  DC0044 = 3C E2 DB 41 9A
  DC0049 = 6C 2E A0 71 E6

There is no group titled L319_ADCM in this file. The `X150_ADCM` name is a
candidate association with the plugin's `ADCM_SYSTEM_A` module key, but the
key mapping and connection between property ID 0x171 and either constant are
not proven. `AlgData.dll` and the platform/module XML schema/provider are
missing. Preserve the candidate values without treating them as values
returned by ALGDATA_GetData.

Decompilation artifacts:
  susp06_key_callers.txt
  susp06_module_lookup.txt
  susp06_module_lookup_callers.txt
  susp06_property_loaders.txt
  susp06_xml_load.txt
  susp06_xml_loader_helpers.txt
