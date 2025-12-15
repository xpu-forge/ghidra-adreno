package adreno;

import ghidra.app.services.AbstractAnalyzer;
import ghidra.app.services.AnalysisPriority;
import ghidra.app.services.AnalyzerType;
import ghidra.app.util.importer.MessageLog;
import ghidra.program.model.address.AddressSetView;
import ghidra.program.model.listing.Program;
import ghidra.util.Msg;
import ghidra.util.task.TaskMonitor;

/**
 * Skeleton analyzer for Qualcomm Adreno GPU shader binaries.
 *
 * Intentionally minimal at this stage — the Adreno ISA is proprietary
 * across all shipping generations (A3xx, A4xx, A5xx, A6xx, A7xx, A8xx)
 * and the SLEIGH specs in data/languages/ are scaffolds. The canonical
 * public reference for future work is Freedreno's `ir3` (in Mesa):
 * src/freedreno/ir3 and src/freedreno/isa.
 *
 * As encoding tables get filled in, this analyzer should grow to cover:
 *   - Predicate-chain reconstruction (p0.x / p0.y / p0.z / p0.w)
 *   - Half vs full register aliasing annotation (r0.x .. r0.w views)
 *   - Texture/sampler descriptor handle propagation (cat5)
 *   - Constant-buffer / UBO load identification (cat6)
 *   - Shader-stage entry point detection (vertex / fragment / compute)
 *   - cat7 barrier/fence annotation on A6xx+
 */
public class AdrenoAnalyzer extends AbstractAnalyzer {

    private static final String NAME = "Adreno Analysis";
    private static final String DESCRIPTION =
        "Qualcomm Adreno analyzer scaffold. Currently a no-op placeholder; " +
        "will grow to handle predicate chains, half/full register aliasing, " +
        "texture/sampler descriptor propagation, and shader-stage entry " +
        "detection as the ISA is recovered from Freedreno ir3.";

    public AdrenoAnalyzer() {
        super(NAME, DESCRIPTION, AnalyzerType.BYTE_ANALYZER);
        setDefaultEnablement(true);
        setPriority(AnalysisPriority.DISASSEMBLY.after());
        setSupportsOneTimeAnalysis();
    }

    @Override
    public boolean canAnalyze(Program program) {
        String processorName = program.getLanguage().getProcessor().toString();
        return processorName.equalsIgnoreCase("Adreno");
    }

    @Override
    public boolean added(Program program, AddressSetView set,
                        TaskMonitor monitor, MessageLog log) {
        String variant = program.getLanguage().getLanguageDescription().getVariant();
        String msg = "Adreno analyzer: variant=" + variant + " (scaffold — no analysis performed yet)";
        log.appendMsg(msg);
        Msg.info(this, msg);
        return true;
    }
}
