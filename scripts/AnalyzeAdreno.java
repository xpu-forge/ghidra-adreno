// Adreno Master Analysis Script
// Runs the Adreno analysis pipeline in sequence for a shader binary.
//
// Usage: Run from Ghidra Script Manager after loading an Adreno shader.
//
// @category Adreno
// @keybinding
// @menupath Analysis.Adreno.Analyze All

import ghidra.app.script.GhidraScript;

public class AnalyzeAdreno extends GhidraScript {

    @Override
    protected void run() throws Exception {
        println("=== Adreno Comprehensive Analysis ===");
        println("Program: " + currentProgram.getName());
        println("Processor: " + currentProgram.getLanguage().getProcessor());
        println("Variant: " + currentProgram.getLanguage().getLanguageDescription().getVariant());
        println("");

        // 1. Force-disassemble at 8-byte boundaries (ir3 is 64-bit per word;
        //    divergent control flow causes linear disassembly to miss code).
        println("--- Phase 1: Force Disassembly ---");
        runScript("DisassembleAll");

        // 2. Print summary disassembly.
        println("");
        println("--- Phase 2: Print Disassembly ---");
        runScript("PrintDisassembly");

        // 3. Surface UNKNOWN opcodes for triage.
        println("");
        println("--- Phase 3: Dump Unknown ---");
        runScript("DumpUnknown");

        // Future phases (skipped here while topic .sinc files are placeholders):
        //   - Predicate-chain reconstruction (p0.x..p0.w)
        //   - Half/full register aliasing annotation (r0.x..r0.w views)
        //   - Texture/sampler descriptor handle propagation (cat5)
        //   - cat7 barrier/fence annotation on A6xx+

        println("");
        println("=== Adreno Analysis Complete ===");
    }
}
