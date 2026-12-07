# EXML decryptor reverse engineering

## Scope and evidence

The target was a local PE32 x86 program named `exml.exe`. It was analyzed
statically in Ghidra; the executable was not run. The analysis recovered the
command-line decrypt path, key blob, and cipher mode.

The command-line function accepts `-decrypt file`. It passes an embedded
`PLAINTEXTKEYBLOB`, mode value `2`, and a decrypt selector to a helper that
calls Windows CryptoAPI `CryptDecrypt`.

The key blob identifies algorithm `0x6603` (`CALG_3DES`) and a 24-byte key.
The helper sets key parameter `4` (`KP_MODE`) to mode `2`
(`CRYPT_MODE_ECB`). The recovered key bytes are:

```text
59 6d 5a 77 5a 6c 51 72 51 33 56 34 64 56 6c 74 4e 54 41 72 57 45 39 73
```

As an ASCII string, those bytes are:

```text
YmZwZlQrQ3V4dVltNTArWE9s
```

The Python implementation uses this key with 3DES in ECB mode, then validates
and removes the final PKCS#5 padding. It rejects ciphertext whose length is
not a multiple of the 8-byte block size and rejects invalid padding.

## Validation

The Python output was compared byte-for-byte with available decrypted files:

| Input | Plaintext size | SHA-256 | Result |
|---|---:|---|---|
| `Security .exml` | 62,889 | `c592e08a3d2bddcda08d51597a9e71057e56f1da8dc7be72c94f591287fa4fdd` | Exact match |
| `MDX_RLM.exml` | 1,027 | `af82060c4092dbe194caea5b51a9e8ee73f57ba9e969b3616d959dd187af633b` | Exact match |
| `MDX_RLM_test.exml` | 1,032 | `78595f44f1c0e428ab75873d8814611fb630d23b544b089a63765e3c4383bea1` | Exact match |

The first two checks were rerun before publication. The local inputs and
plaintext files are not included in this repository.

## Limits

The decryptor only decodes files compatible with this transform. Decryption
does not establish that a file is complete, current, or applicable to a given
vehicle.

The available `MDX_RLM.exml` decrypts to a manually created stub. Its small
data-identifier list does not prove that the vehicle lacks other identifiers.
The current local extraction does not contain the L319/PCM network profile or
`AlgData.dll`.

This embedded EXML key is separate from UDS diagnostic security keys. The tool
does not unlock an ECU or provide diagnostic addresses.

## References

- Microsoft, [ALG_ID values](https://learn.microsoft.com/en-us/windows/win32/seccrypto/alg-id)
- Microsoft, [CryptSetKeyParam](https://learn.microsoft.com/en-us/windows/win32/api/wincrypt/nf-wincrypt-cryptsetkeyparam)
- Ghidra notes and local executable SHA-256 were recorded in the private
  analysis workspace. Proprietary executables, DLLs, and EXML data are not
  redistributed here.
