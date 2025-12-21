// Force disassembly of every address in executable blocks at 8-byte boundaries.
// Adreno (ir3) instructions are 64-bit (8 bytes) per word, so we attempt
// disassembly at every 8-byte aligned address to catch code that isn't
// reachable via normal flow analysis.
//
// @category Adreno
// @keybinding
// @menupath Analysis.Adreno.Disassemble All

import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.*;
import ghidra.program.model.address.*;

public class DisassembleAll extends GhidraScript {

    @Override
    protected void run() throws Exception {
        Memory memory = currentProgram.getMemory();
        int disCount = 0;

        for (MemoryBlock block : memory.getBlocks()) {
            if (monitor.isCancelled()) break;
            if (!block.isExecute() || !block.isInitialized()) continue;

            Address start = block.getStart();
            Address end = block.getEnd();
            long size = block.getSize();

            println("Force-disassembling: " + block.getName() +
                    " [" + start + " - " + end + "] (" + size + " bytes)");

            Address addr = start;
            long offset = addr.getOffset();
            if (offset % 8 != 0) {
                addr = addr.add(8 - (offset % 8));
            }

            while (addr.compareTo(end) <= 0) {
                if (monitor.isCancelled()) break;

                Instruction existing = getInstructionAt(addr);
                if (existing == null) {
                    try {
                        disassemble(addr);
                        disCount++;
                    } catch (Exception e) {
                        // skip addresses that fail to disassemble
                    }
                }
                try {
                    addr = addr.add(8);
                } catch (Exception e) {
                    break;
                }
            }
        }

        InstructionIterator iter = currentProgram.getListing().getInstructions(true);
        int total = 0, unknown = 0;
        while (iter.hasNext()) {
            if (monitor.isCancelled()) break;
            Instruction instr = iter.next();
            total++;
            String m = instr.getMnemonicString();
            if ("UNKNOWN".equals(m) || (m != null && m.endsWith("_unk"))) unknown++;
        }

        println("Force disassembly touched " + disCount + " new address(es)");
        println("Total: " + total + " instructions, " + unknown + " UNKNOWN");
    }
}
