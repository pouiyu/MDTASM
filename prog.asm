; REG3 从0开始累加1的程序
IMM 1           ; R0 = 1
MOV R3, R3      ; R3 = R3 (占位，保持R3不变)
MOV R1, R3      ; R1 = R3
MOV R2, R0      ; R2 = R0 (常数1)
ADD R3          ; R3 = R1 + R2 (R3 = R3 + 1)
IMM 0
JMP R0          ; 无条件跳转到地址1 (R0=1)