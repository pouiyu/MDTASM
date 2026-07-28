#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
MDT CPU 二级汇编器
支持:
  - 高级语法: MOV R3, 63 自动拆分为 IMM 63; MOV R3, R0
  - 标签和跳转目标
  - 伪指令: ORG, DB, DW, EQU
  - 注释和空行处理
  - 自动地址计算

用法: python mdtasm2.py input.asm -o output.txt
"""

import sys
import os
import argparse
import re

class AssemblerV2:
    def __init__(self):
        # 寄存器映射
        self.registers = {
            'R0': 0, 'R1': 1, 'R2': 2, 'R3': 3,
            'R4': 4, 'R5': 5,
            'r0': 0, 'r1': 1, 'r2': 2, 'r3': 3,
            'r4': 4, 'r5': 5
        }
        
        # 算术操作码 (OPCODE=1)
        self.alu_ops = {
            'AND': 0, 'OR': 1, 'NOT': 2, 'ADD': 3,
            'SUB': 4, 'MUL': 5, 'DIV': 6,
            'and': 0, 'or': 1, 'not': 2, 'add': 3,
            'sub': 4, 'mul': 5, 'div': 6
        }
        
        # 跳转条件 (OPCODE=3)
        self.jump_conds = {
            'JMP': 4, 'JE': 1, 'JNE': 5, 'JG': 7,
            'JGE': 6, 'JL': 3, 'JLE': 2,
            'JZ': 1, 'JNZ': 5,
            'jmp': 4, 'je': 1, 'jne': 5, 'jg': 7,
            'jge': 6, 'jl': 3, 'jle': 2,
            'jz': 1, 'jnz': 5
        }
        
        # 输出缓冲区
        self.output = [0] * 512
        self.current_addr = 0
        self.labels = {}
        self.equ_constants = {}
        self.pass1_code = []
        self.pass2_code = []
        
    def parse_reg(self, reg):
        """解析寄存器"""
        reg = reg.strip().upper()
        if reg in self.registers:
            return self.registers[reg]
        raise ValueError(f"无效寄存器: {reg}")

    def parse_imm(self, imm):
        """解析立即数，支持十进制、十六进制、二进制"""
        imm = imm.strip()
        # 处理 EQU 常量
        if imm in self.equ_constants:
            return self.equ_constants[imm]
        
        if imm.startswith('0x') or imm.startswith('0X'):
            val = int(imm, 16)
        elif imm.startswith('0b') or imm.startswith('0B'):
            val = int(imm, 2)
        elif imm.startswith('$'):
            val = int(imm[1:], 16)
        else:
            val = int(imm)
        
        if val < 0 or val > 63:
            raise ValueError(f"立即数超出范围(0-63): {val}")
        return val

    def parse_label(self, label):
        """解析标签地址"""
        label = label.strip()
        if label in self.labels:
            return self.labels[label]
        raise ValueError(f"未定义的标签: {label}")

    def expand_macro(self, mnemonic, parts):
        """展开高级指令"""
        expanded = []
        
        # ============================================
        # MOV Rd, #imm  -> IMM imm; MOV Rd, R0
        # ============================================
        if mnemonic.upper() == 'MOV' and len(parts) >= 3:
            dest = parts[1]
            src = parts[2]
            
            # 检测是否为立即数
            is_imm = False
            imm_value = None
            
            # 检查各种立即数格式
            if src.startswith('#'):
                is_imm = True
                imm_value = self.parse_imm(src[1:])
            elif src.startswith('0x') or src.startswith('0b') or src.startswith('$'):
                is_imm = True
                imm_value = self.parse_imm(src)
            elif src.lstrip('-').isdigit():
                is_imm = True
                imm_value = self.parse_imm(src)
            elif src in self.equ_constants:
                is_imm = True
                imm_value = self.equ_constants[src]
            
            if is_imm:
                # 展开为两条指令
                if imm_value is not None:
                    # IMM 立即数 (写入R0)
                    expanded.append(('IMM', [str(imm_value)]))
                    # MOV Rd, R0
                    expanded.append(('MOV', [dest, 'R0']))
                    return expanded
        
        # 其他指令保持不变
        return None

    def assemble_line_pass1(self, line_num, line):
        """第一遍：收集标签和处理伪指令"""
        # 去除注释
        line = line.split(';')[0].strip()
        if not line:
            return
        
        # 处理 EQU 伪指令
        if ' EQU ' in line or ' EQU\t' in line:
            parts = re.split(r'[,\s]+', line)
            parts = [p for p in parts if p]
            if len(parts) >= 3 and parts[1].upper() == 'EQU':
                name = parts[0]
                value = self.parse_imm(parts[2])
                self.equ_constants[name] = value
                return
        
        # 检查标签
        label_match = re.match(r'^([a-zA-Z_][a-zA-Z0-9_]*):', line)
        if label_match:
            label = label_match.group(1)
            self.labels[label] = self.current_addr
            # 移除标签继续处理
            line = line[len(label)+1:].strip()
            if not line:
                return
        
        # 处理 ORG 伪指令
        if line.upper().startswith('ORG'):
            parts = line.split()
            if len(parts) >= 2:
                addr = self.parse_imm(parts[1])
                if addr < 0 or addr >= 512:
                    raise ValueError(f"ORG地址超出范围(0-511): {addr}")
                self.current_addr = addr
            return
        
        # 处理 DB/DW 伪指令
        if line.upper().startswith('DB') or line.upper().startswith('DW'):
            # 数据定义占多个字节
            parts = line.split()
            if len(parts) >= 2:
                # 简单处理：每个数据占1字节
                for arg in parts[1:]:
                    if arg.startswith('"') and arg.endswith('"'):
                        # 字符串
                        for ch in arg[1:-1]:
                            self.current_addr += 1
                    elif arg.startswith("'") and arg.endswith("'"):
                        self.current_addr += 1
                    else:
                        self.current_addr += 1
            return
        
        # 普通指令占1字节
        self.current_addr += 1

    def assemble_line_pass2(self, line_num, line):
        """第二遍：生成机器码"""
        # 去除注释
        line = line.split(';')[0].strip()
        if not line:
            return []
        
        # 跳过 EQU 伪指令
        if ' EQU ' in line or ' EQU\t' in line:
            return []
        
        # 处理标签（移除）
        label_match = re.match(r'^([a-zA-Z_][a-zA-Z0-9_]*):', line)
        if label_match:
            line = line[len(label_match.group(1))+1:].strip()
            if not line:
                return []
        
        # 处理 ORG 伪指令
        if line.upper().startswith('ORG'):
            parts = line.split()
            if len(parts) >= 2:
                addr = self.parse_imm(parts[1])
                self.current_addr = addr
            return []
        
        # 处理 DB/DW 伪指令
        if line.upper().startswith('DB') or line.upper().startswith('DW'):
            parts = line.split()
            result = []
            if len(parts) >= 2:
                for arg in parts[1:]:
                    if arg.startswith('"') and arg.endswith('"'):
                        # 字符串
                        for ch in arg[1:-1]:
                            result.append(ord(ch))
                            self.current_addr += 1
                    elif arg.startswith("'") and arg.endswith("'"):
                        result.append(ord(arg[1]))
                        self.current_addr += 1
                    else:
                        val = self.parse_imm(arg)
                        if val < 0 or val > 255:
                            raise ValueError(f"数据超出字节范围(0-255): {val}")
                        result.append(val)
                        self.current_addr += 1
            return result
        
        # 解析指令
        parts = re.split(r'[,\s]+', line)
        parts = [p for p in parts if p]
        if not parts:
            return []
        
        mnemonic = parts[0]
        
        # 尝试展开宏指令
        expanded = self.expand_macro(mnemonic, parts)
        if expanded:
            result = []
            for new_mnemonic, new_parts in expanded:
                # 递归调用自己来处理展开后的指令
                new_line = f"{new_mnemonic} {' '.join(new_parts)}"
                result.extend(self.assemble_line_pass2(line_num, new_line))
            return result
        
        # ============================================
        # 一级指令直接汇编
        # ============================================
        
        # IMM 0~63 : 立即数加载到R0
        if mnemonic.upper() == 'IMM':
            if len(parts) < 2:
                raise ValueError("IMM 需要立即数参数")
            value = self.parse_imm(parts[1])
            opcode = 0
            machine_code = (opcode << 6) | value
            self.current_addr += 1
            return [machine_code]
        
        # 算术指令
        elif mnemonic.upper() in self.alu_ops:
            if len(parts) < 2:
                raise ValueError(f"{mnemonic} 需要目标寄存器")
            dest_reg = self.parse_reg(parts[1])
            opcode = 1
            alu_op = self.alu_ops[mnemonic.upper()]
            operand = (dest_reg << 3) | alu_op
            machine_code = (opcode << 6) | operand
            self.current_addr += 1
            return [machine_code]
        
        # MOV Rd, Rs
        elif mnemonic.upper() == 'MOV':
            if len(parts) < 3:
                raise ValueError("MOV 需要目标寄存器和源寄存器")
            dest_reg = self.parse_reg(parts[1])
            src_reg = self.parse_reg(parts[2])
            opcode = 2
            operand = (src_reg << 3) | dest_reg
            machine_code = (opcode << 6) | operand
            self.current_addr += 1
            return [machine_code]
        
        # 跳转指令
        elif mnemonic.upper() in self.jump_conds:
            if len(parts) < 2:
                raise ValueError(f"{mnemonic} 需要目标寄存器或标签")
            target = parts[1]
            
            # 检查是否为标签
            if target in self.labels:
                # 标签地址需要加载到R0
                addr = self.labels[target]
                if addr < 0 or addr > 63:
                    raise ValueError(f"标签地址超出范围(0-63): {addr}")
                # 生成两条指令: IMM addr; JMP R0
                result = []
                result.append((0 << 6) | addr)  # IMM addr
                opcode = 3
                cond = self.jump_conds[mnemonic.upper()]
                operand = (0 << 3) | cond  # 使用R0
                result.append((opcode << 6) | operand)
                self.current_addr += 2
                return result
            else:
                # 寄存器跳转
                target_reg = self.parse_reg(target)
                opcode = 3
                cond = self.jump_conds[mnemonic.upper()]
                operand = (target_reg << 3) | cond
                machine_code = (opcode << 6) | operand
                self.current_addr += 1
                return [machine_code]
        
        raise ValueError(f"未知指令: {mnemonic}")

    def assemble(self, code):
        """两遍汇编"""
        lines = code.split('\n')
        
        # 第一遍：收集标签
        self.labels = {}
        self.equ_constants = {}
        self.current_addr = 0
        
        for line_num, line in enumerate(lines, 1):
            try:
                self.assemble_line_pass1(line_num, line)
            except ValueError as e:
                raise ValueError(f"第一遍第{line_num}行错误: {e}\n  {line}")
        
        # 第二遍：生成机器码
        self.output = [0] * 512
        self.current_addr = 0
        machine_code = []
        
        for line_num, line in enumerate(lines, 1):
            try:
                result = self.assemble_line_pass2(line_num, line)
                if result:
                    machine_code.extend(result)
                    for i, code in enumerate(result):
                        addr = self.current_addr - len(result) + i
                        if addr >= 512:
                            raise ValueError(f"程序超出512字节限制")
                        self.output[addr] = code
            except ValueError as e:
                raise ValueError(f"第二遍第{line_num}行错误: {e}\n  {line}")
        
        return self.output


def main():
    parser = argparse.ArgumentParser(
        description='MDT CPU 二级汇编器',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
高级特性:
  MOV R3, 63      -> 自动展开为: IMM 63; MOV R3, R0
  JMP label       -> 自动计算标签地址并加载到R0
  EQU 常量         -> 定义常量: COUNT EQU 10

指令格式:
  算术指令:
    IMM 0~63        ; R0 = 立即数
    ADD R0~5        ; R0~5 = R1 + R2
    SUB R0~5        ; R0~5 = R1 - R2
    MUL R0~5        ; R0~5 = R1 * R2
    DIV R0~5        ; R0~5 = R1 / R2
    AND R0~5        ; R0~5 = R1 & R2
    OR R0~5         ; R0~5 = R1 | R2
    NOT R0~5        ; R0~5 = ~R1
  
  数据传送:
    MOV R0~5, R0~5  ; Rd = Rs
    MOV R0~5, 0~63  ; Rd = 立即数 (自动展开)
  
  跳转指令:
    JMP R0~5        ; 无条件跳转
    JMP label       ; 跳转到标签 (自动计算地址)
    JE R0~5         ; 等于0跳转
    JNE R0~5        ; 不等于0跳转
    JG R0~5         ; 大于0跳转
    JGE R0~5        ; 大于等于0跳转
    JL R0~5         ; 小于0跳转
    JLE R0~5        ; 小于等于0跳转
  
  伪指令:
    ORG 0x100       ; 设置当前位置
    DB 1,2,3        ; 定义字节数据
    DB "Hello"      ; 定义字符串
    COUNT EQU 10    ; 定义常量

示例程序:
  COUNT EQU 10     ; 定义常量
  ORG 0x000        ; 从地址0开始
  
  MOV R3, 0        ; R3 = 0 (初始化)
  MOV R0, COUNT    ; R0 = 10
  
  loop:
  MOV R1, R3       ; R1 = R3
  MOV R2, R0       ; R2 = R0
  ADD R3           ; R3 = R1 + R2
  JMP loop         ; 跳转到loop标签
'''
    )
    
    parser.add_argument('input', help='输入文件 (.asm 或 .s)')
    parser.add_argument('-o', '--output', help='输出文件 (默认: 输入文件名.txt)')
    parser.add_argument('--debug', action='store_true', help='显示调试信息')
    
    args = parser.parse_args()
    
    # 检查输入文件
    if not os.path.exists(args.input):
        print(f"错误: 文件不存在 - {args.input}")
        sys.exit(1)
    
    # 输出文件名
    if args.output:
        output_file = args.output
    else:
        base = os.path.splitext(args.input)[0]
        output_file = base + '.txt'
    
    # 读取源代码
    try:
        with open(args.input, 'r', encoding='utf-8') as f:
            code = f.read()
    except Exception as e:
        print(f"错误: 无法读取输入文件 - {e}")
        sys.exit(1)
    
    # 汇编
    assembler = AssemblerV2()
    try:
        machine_code = assembler.assemble(code)
        
        if args.debug:
            print(f"标签表: {assembler.labels}")
            print(f"常量表: {assembler.equ_constants}")
            print(f"程序大小: {assembler.current_addr} 字节")
            print(f"机器码: {machine_code[:assembler.current_addr]}")
        
        # 写入输出文件
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(str(machine_code))
        
        print(f"汇编成功!")
        print(f"输入: {args.input}")
        print(f"输出: {output_file}")
        print(f"程序大小: {assembler.current_addr} 字节")
        
    except ValueError as e:
        print(f"汇编错误: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()