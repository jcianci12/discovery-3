Target 00416efc
FUN_00416efc @ 00416efc

int FUN_00416efc(int param_1,undefined4 param_2,int param_3,int param_4,int param_5,int param_6,
                int param_7,int param_8,int param_9,int param_10,int param_11,int param_12,
                int param_13,int param_14,int param_15)

{
  undefined2 uVar1;
  uint uVar2;
  uint uVar3;
  int unaff_r13;
  int iVar4;
  uint uVar5;
  
  uVar2 = param_4 * param_3;
  uVar3 = ((int)(param_6 * param_5 - uVar2) / 0x10000) * param_7;
  uVar3 = ((int)uVar2 >> 1) + (uint)((int)uVar2 < 0 && (uVar2 & 1) != 0) +
          ((int)uVar3 >> 1) + (uint)((int)uVar3 < 0 && (uVar3 & 1) != 0);
  uVar2 = param_9 * param_8;
  uVar5 = ((int)(param_11 * param_10 - uVar2) / 0x10000) * param_12;
  uVar2 = ((int)uVar2 >> 1) + (uint)((int)uVar2 < 0 && (uVar2 & 1) != 0) +
          ((int)uVar5 >> 1) + (uint)((int)uVar5 < 0 && (uVar5 & 1) != 0);
  iVar4 = param_13 + ((int)uVar2 >> 0xd) + (uint)((int)uVar2 < 0 && (uVar2 & 0x1fff) != 0) + param_1
          + ((int)uVar3 >> 0xd) + (uint)((int)uVar3 < 0 && (uVar3 & 0x1fff) != 0);
  uVar2 = FUN_00407bb4(iVar4);
  uVar1 = FUN_00408aa0(((int)uVar2 >> 1) + (uint)((int)uVar2 < 0 && (uVar2 & 1) != 0));
  *(undefined2 *)(unaff_r13 + -0x5fca) = uVar1;
  if (param_15 < iVar4) {
    iVar4 = param_15;
  }
  else if (iVar4 < param_14) {
    iVar4 = param_14;
  }
  return iVar4;
}


