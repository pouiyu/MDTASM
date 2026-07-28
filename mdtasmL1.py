#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
MDT CPU 一级汇编器
支持指令:
  IMM 0~63        ; R0 = 立即数 (0-63)
  ADD R0~5        ; R0~5 = R1 + R2
  SUB R0~5        ; R0~5 = R1 - R2
  MUL R0~5        ; R0~5 = R1 * R2
  DIV R0~5        ; R0~5 = R1 / R2
  AND R0~5        ; R0~5 = R1 & R2
  OR R0~5         ; R0~5 = R1 | R2
  NOT R0~5        ; R0~5 = ~R1
  MOV R0~5, R0~5  ; Rd = Rs
  JMP R0~5        ; 无条件跳转
  JE R0~5         ; 等于0跳转 (COND == 0)
  JNE R0~5        ; 不等于0跳转 (COND != 0)
  JG R0~5         ; 大于0跳转 (COND > 0)
  JGE R0~5        ; 大于等于0跳转 (COND >= 0)
  JL R0~5         ; 小于0跳转 (COND < 0)
  JLE R0~5        ; 小于等于0跳转 (COND <= 0)
  JZ R0~5         ; 等于0跳转 (COND == 0) 同JE
  JNZ R0~5        ; 不等于0跳转 (COND != 0) 同JNE
  JMP R0~5        ; 无条件跳转 (COND: 始终跳转)
  NOP             ; 空操作 (无条件跳转，但无效果)
"""

import sys
import os
import argparse

class Assembler:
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
        # PARA2: 0=永不跳转, 1=等于0, 2=小于等于0, 3=小于0
        #        4=无条件跳转, 5=不等于0, 6=大于等于0, 7=大于0
        self.jump_conds = {
            # 无条件跳转
            'JMP': 4, 'jmp': 4,
            'JMPR': 4, 'jmpr': 4,  # 无条件跳转的别名
            
            # 等于0跳转
            'JE': 1, 'je': 1,
            'JZ': 1, 'jz': 1,      # Zero (等于0)
            'JEQ': 1, 'jeq': 1,    # Equal (等于)
            
            # 不等于0跳转
            'JNE': 5, 'jne': 5,
            'JNZ': 5, 'jnz': 5,    # Not Zero (不等于0)
            'JNEQ': 5, 'jneq': 5,  # Not Equal (不等于)
            
            # 大于0跳转
            'JG': 7, 'jg': 7,
            'JGT': 7, 'jgt': 7,    # Greater Than (大于)
            'JA': 7, 'ja': 7,      # Above (大于，无符号)
            
            # 大于等于0跳转
            'JGE': 6, 'jge': 6,
            'JGT': 6, 'jgt': 6,    # Greater or Equal (大于等于)
            'JAE': 6, 'jae': 6,    # Above or Equal (大于等于，无符号)
            
            # 小于0跳转
            'JL': 3, 'jl': 3,
            'JLT': 3, 'jlt': 3,    # Less Than (小于)
            'JB': 3, 'jb': 3,      # Below (小于，无符号)
            
            # 小于等于0跳转
            'JLE': 2, 'jle': 2,
            'JLE': 2, 'jle': 2,    # Less or Equal (小于等于)
            'JBE': 2, 'jbe': 2,    # Below or Equal (小于等于，无符号)
            
            # 永不跳转 (调试用)
            'JNEVER': 0, 'jnever': 0,
            'JNO': 0, 'jno': 0,    # Never Jump
        }
        
        self.output = [0] * 512
        self.current_addr = 0

    def parse_reg(self, reg):
        """解析寄存器"""
        reg = reg.strip()
        if reg in self.registers:
            return self.registers[reg]
        raise ValueError(f"无效寄存器: {reg}")

    def parse_imm(self, imm):
        """解析立即数"""
        imm = imm.strip()
        if imm.startswith('0x'):
            val = int(imm, 16)
        elif imm.startswith('0b'):
            val = int(imm, 2)
        else:
            val = int(imm)
        if val < 0 or val > 63:
            raise ValueError(f"立即数超出范围(0-63): {val}")
        return val

    def assemble_line(self, line):
        """汇编单行指令"""
        # 去除注释
        line = line.split(';')[0].strip()
        if not line:
            return None
        
        # 处理标签（跳过）
        if ':' in line:
            line = line.split(':', 1)[1].strip()
            if not line:
                return None
        
        parts = line.replace(',', ' ').split()
        if not parts:
            return None
        
        mnemonic = parts[0]
        
        # ============================================
        # NOP : 空操作
        # ============================================
        if mnemonic.upper() == 'NOP':
            # 使用 JMP R0 但条件为永不跳转 (实际上什么都不做)
            # 但更好的实现：使用跳转指令但条件为0 (永不跳转)
            # JMP R0 但 PARA2=0 表示永不跳转
            opcode = 3
            cond = 0  # 永不跳转
            target = 0  # R0
            operand = (target << 3) | cond
            machine_code = (opcode << 6) | operand
            return machine_code
        
        # ============================================
        # IMM 0~63 : 立即数加载到R0
        # ============================================
        if mnemonic.upper() == 'IMM':
            if len(parts) < 2:
                raise ValueError("IMM 需要立即数参数")
            value = self.parse_imm(parts[1])
            opcode = 0
            machine_code = (opcode << 6) | value
            return machine_code
        
        # ============================================
        # ADD R0~5 : R0~5 = R1 + R2
        # SUB R0~5 : R0~5 = R1 - R2
        # MUL R0~5 : R0~5 = R1 * R2
        # DIV R0~5 : R0~5 = R1 / R2
        # AND R0~5 : R0~5 = R1 & R2
        # OR R0~5  : R0~5 = R1 | R2
        # NOT R0~5 : R0~5 = ~R1
        # ============================================
        elif mnemonic.upper() in self.alu_ops:
            if len(parts) < 2:
                raise ValueError(f"{mnemonic} 需要目标寄存器")
            dest_reg = self.parse_reg(parts[1])
            opcode = 1
            alu_op = self.alu_ops[mnemonic.upper()]
            operand = (dest_reg << 3) | alu_op
            machine_code = (opcode << 6) | operand
            return machine_code
        
        # ============================================
        # MOV R0~5, R0~5 : Rd = Rs
        # ============================================
        elif mnemonic.upper() == 'MOV':
            if len(parts) < 3:
                raise ValueError("MOV 需要目标寄存器和源寄存器")
            dest_reg = self.parse_reg(parts[1])
            src_reg = self.parse_reg(parts[2])
            opcode = 2
            operand = (src_reg << 3) | dest_reg
            machine_code = (opcode << 6) | operand
            return machine_code
        
        # ============================================
        # 跳转指令集
        # JMP R0~5   : 无条件跳转
        # JE R0~5    : 等于0跳转
        # JNE R0~5   : 不等于0跳转
        # JG R0~5    : 大于0跳转
        # JGE R0~5   : 大于等于0跳转
        # JL R0~5    : 小于0跳转
        # JLE R0~5   : 小于等于0跳转
        # JZ R0~5    : 等于0跳转 (同JE)
        # JNZ R0~5   : 不等于0跳转 (同JNE)
        # JNEVER R0~5: 永不跳转
        # ============================================
        elif mnemonic.upper() in self.jump_conds:
            if len(parts) < 2:
                raise ValueError(f"{mnemonic} 需要目标寄存器")
            target_reg = self.parse_reg(parts[1])
            opcode = 3
            cond = self.jump_conds[mnemonic.upper()]
            operand = (target_reg << 3) | cond
            machine_code = (opcode << 6) | operand
            return machine_code
        
        raise ValueError(f"未知指令: {mnemonic}")

    def assemble(self, code):
        """汇编整个程序"""
        self.output = [0] * 512
        self.current_addr = 0
        lines = code.split('\n')
        
        for line_num, line in enumerate(lines, 1):
            try:
                # 跳过空行
                if not line.strip():
                    continue
                
                machine_code = self.assemble_line(line)
                if machine_code is not None:
                    if self.current_addr >= 512:
                        raise ValueError(f"程序超出512字节限制 (地址{self.current_addr})")
                    self.output[self.current_addr] = machine_code
                    self.current_addr += 1
                    
            except ValueError as e:
                raise ValueError(f"第{line_num}行错误: {e}\n  {line}")
        
        return self.output


def main():
    parser = argparse.ArgumentParser(
        description='MDT CPU 一级汇编器',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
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
  
  跳转指令:
    JMP R0~5        ; 无条件跳转
    JE R0~5         ; 等于0跳转 (COND == 0)
    JNE R0~5        ; 不等于0跳转 (COND != 0)
    JG R0~5         ; 大于0跳转 (COND > 0)
    JGE R0~5        ; 大于等于0跳转 (COND >= 0)
    JL R0~5         ; 小于0跳转 (COND < 0)
    JLE R0~5        ; 小于等于0跳转 (COND <= 0)
    JZ R0~5         ; 等于0跳转 (同JE)
    JNZ R0~5        ; 不等于0跳转 (同JNE)
    JNEVER R0~5     ; 永不跳转 (调试用)
  
  其他:
    NOP             ; 空操作

示例程序 (REG3累加):
  IMM 1           ; R0 = 1
  MOV R1, R3      ; R1 = R3
  MOV R2, R0      ; R2 = R0
  ADD R3          ; R3 = R1 + R2
  JMP R0          ; 无条件跳转到地址1 (R0=1)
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
    assembler = Assembler()
    try:
        machine_code = assembler.assemble(code)
        
        if args.debug:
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