package adreno;

import java.util.ArrayList;
import java.util.Collection;
import java.util.List;

import ghidra.app.util.bin.ByteProvider;
import ghidra.app.util.opinion.LoadSpec;
import ghidra.app.util.opinion.RawBinaryLoader;

/**
 * Placeholder loader for Qualcomm Adreno GPU shader binaries.
 *
 * Adreno shader binaries do not have a public, standalone container format.
 * In practice they appear:
 *   - Embedded inside Android driver blobs and graphics command streams
 *   - As IR3 binary dumps produced by Mesa's `turnip` / Freedreno
 *     (IR3_SHADER_DEBUG=disasm, MESA_DEBUG=tu, etc.)
 *   - As fragments captured from RenderDoc / GPU traces
 *
 * Until a target container format is identified, users should import as a
 * raw binary with the appropriate Adreno:LE:32:&lt;variant&gt; language
 * manually.
 *
 * This subclass exists so the extension registers an Adreno-aware loader
 * entry point; today it offers no opinions beyond the base raw-binary
 * loader.
 */
public class AdrenoLoader extends RawBinaryLoader {

    @Override
    public String getName() {
        return "Qualcomm Adreno (raw)";
    }

    @Override
    public Collection<LoadSpec> findSupportedLoadSpecs(ByteProvider provider) {
        List<LoadSpec> specs = new ArrayList<>();
        return specs;
    }
}
