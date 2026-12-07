# VM Control And Probe Notes

## Shared Folder

Both `JLR_SDD` and `JLR_SDD_130` have a VirtualBox shared folder named:

```text
share
```

Inside XP it should be reachable as:

```text
\\VBOXSVR\share
```

This maps to the host folder:

```text
C:\Users\jcian\OneDrive\Desktop\IT\discovery 3\sdd reverse engineering\j2534_proxy
```

## Live J2534 MITM Probe

From inside the VM, open:

```text
\\VBOXSVR\share\mitm_deploy
```

Run:

```bat
install_and_watch_mitm_vm.bat
```

Leave that window open while using SDD. It installs the MITM and copies logs
back to:

```text
\\VBOXSVR\share\vm_logs\j2534_mitm_log.txt
```

On the host:

```powershell
powershell -ExecutionPolicy Bypass -File "C:\Users\jcian\OneDrive\Desktop\IT\discovery 3\sdd reverse engineering\j2534_proxy\tail_mitm_log_host.ps1"
```

## VirtualBox Console Access

`JLR_SDD` has VirtualBox VRDE enabled on localhost:

```text
127.0.0.1:5000
```

This is host-side console access, not a hidden guest service.

Rollback inside the VM:

```bat
\\VBOXSVR\share\mitm_deploy\rollback_mitm_vm.bat
```
