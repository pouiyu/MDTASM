; MDT CPU 二级汇编器测试程序
; REG3 从0开始每次加10

COUNT EQU 10     ; 定义常量
ORG 0x000        ; 从地址0开始

MOV R3, 0        ; R3 = 0 (初始化)
MOV R0, COUNT    ; R0 = 10

loop:            ; 标签定义
MOV R1, R3       ; R1 = R3
MOV R2, R0       ; R2 = R0 (10)
ADD R3           ; R3 = R1 + R2 (R3 = R3 + 10)
JMP loop         ; 跳转到loop标签

ORG 0x100        ; 数据区
DB 0x55, 0xAA    ; 定义数据
DB "Hello"       ; 定义字符串