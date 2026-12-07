# Notice

## Purpose

This repository documents interoperability research on a 2007 Land Rover
Discovery 3 (L319) that the author owns. The goal is to diagnose and calibrate
the air suspension without dealer-only equipment.

## Third-party material

The following remain the property of their respective owners and are **not**
included in this repository:

- Jaguar Land Rover Symptom Driven Diagnostics (SDD) and all of its components
- `exml.exe`, `testman.exe`, `SDDConfiguration.exe`, and any JLR DLL
- EXML data files and their decrypted output
- Extracted SDD archives, JAR files, and VM images

The repository holds only original source code, original research notes, and
recovered format descriptions. No JLR binary is redistributed.

## What is included

- Original Python and C source written by the author
- Recovered constants needed for interoperability (file-format key, DID and
  IOControl identifiers, CAN identifiers)
- Research notes that describe observed behaviour

## Limits

- EXML decryption does not prove that a file is complete, current, or correct
  for a given vehicle.
- The EXML file-format key is not a UDS security key. It does not unlock an ECU.
- A working diagnostic unlock does not grant access to immobiliser, key, or
  mileage functions.

## Use

Use this material only on vehicles that you own or are authorised to service.
Diagnostic writes can cause damage. Confirm every sequence on a bench ECU
before you apply it to a vehicle.

## Takedown

If you hold rights to material referenced here and you object to its presence,
open an issue and the material will be removed.
