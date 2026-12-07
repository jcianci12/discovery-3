# MongoosePro JLR J2534 MITM

This is a forwarding shim for live SDD + real Mongoose use.

It keeps the real DrewTech DLL in the path and logs SDD's J2534 calls to:

```text
C:\j2534_mitm_log.txt
```

## Build

Build as a 32-bit DLL because SDD 130 is 32-bit:

```bat
build_mitm.bat
```

Output:

```text
monpj432_mitm.dll
```

## Install In The XP VM

In:

```text
C:\Program Files\Drew Technologies, Inc\J2534\MongoosePro JLR\
```

Preserve the original:

```bat
copy monpj432.dll monpj432_real.dll
```

Install the shim as the DLL SDD loads:

```bat
copy /Y monpj432_mitm.dll monpj432.dll
```

Then run SDD normally with the real Mongoose passed through to the VM.

## Expected Output

The log should show:

- `PassThruOpen`
- `PassThruReadVersion`
- `PassThruConnect`
- `PassThruIoctl`
- `PassThruStartMsgFilter`
- `PassThruWriteMsgs`
- `PassThruReadMsgs`

The most useful records are the `PassThruConnect` protocol/flags/baud, message
filters, any `J1962_PINS` or pin-switching config in `PassThruIoctl`, and
`PassThruWriteMsgs` payloads for `0x22 ReadDataByIdentifier`.

## Roll Back

```bat
copy /Y monpj432_real.dll monpj432.dll
```
