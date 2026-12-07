# Discovery 3 EXML decryptor

This repository contains a small Python tool that decrypts compatible JLR SDD
EXML files. It reproduces the transform in the local `exml.exe` utility.

## What it does

Static analysis of `exml.exe` showed that its decrypt path uses Windows
CryptoAPI with a 24-byte `CALG_3DES` key and ECB mode. The program reads and
writes data in chunks. The Python tool reproduces the resulting 3DES-ECB
decryption and removes PKCS#5 padding.

The key is embedded in `exml.exe`. The tool does not contact a server and does
not need `exml.exe` at runtime.

## Requirements

- Python 3.10 or later
- `cryptography` Python package

Install the package:

```console
python -m pip install cryptography
```

## Use

Write decrypted data to a new file:

```console
python decrypt_exml.py input.exml output.xml
```

Check decrypted bytes against a known plaintext without writing output:

```console
python decrypt_exml.py input.exml --against known-plaintext.xml
```

Without an output path, the tool prints a short text preview and the SHA-256
hash. It does not overwrite the input file.

## Verification

The implementation was compared byte-for-byte with available local decrypted
files. These checks passed:

| Input | Plaintext size | Plaintext SHA-256 |
|---|---:|---|
| `Security .exml` | 62,889 bytes | `c592e08a3d2bddcda08d51597a9e71057e56f1da8dc7be72c94f591287fa4fdd` |
| `MDX_RLM.exml` | 1,027 bytes | `af82060c4092dbe194caea5b51a9e8ee73f57ba9e969b3616d959dd187af633b` |

The source EXML files and decrypted files are not included. Use files that you
are authorized to access.

## Important limits

- 3DES-ECB is legacy cryptography. This tool reproduces an existing file
  format; it is not suitable for protecting new data.
- Decryption does not guarantee that a file contains a complete ECU profile.
- The available RLM MDX file decrypts to a small, manually created stub. It
  does not provide a full L319 diagnostic profile.
- The EXML key is not a vehicle UDS security key.

This project documents interoperability research. JLR SDD and its components
remain the property of their respective owners. Use this tool only with files
you are authorized to inspect.

## Technical notes

See [REVERSE_ENGINEERING.md](REVERSE_ENGINEERING.md) for analysis details,
evidence, and known limitations.

## Related Discovery 3 CAN research

The broader project and published CAN-bus articles are available at
[TekOnline](https://www.tekonline.com.au/discovery-3-can-part-10-exml-and-calibration/).
