import java.io.*;
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import ghidra.program.model.address.Address;

public class FindDataWriteRefs extends GhidraScript {
    public void run() throws Exception {
        long value = Long.parseLong(getScriptArgs()[0], 16);
        String path = getScriptArgs()[1];
        Address target = toAddr(value);
        try (PrintWriter out = new PrintWriter(new FileWriter(path))) {
            out.println("Target data address " + target);
            Data data = currentProgram.getListing().getDefinedDataAt(target);
            if (data != null) out.println("DATA " + data.getDataType().getName() + " value=" + data.getValue());
            DecompInterface d = new DecompInterface();
            d.openProgram(currentProgram);
            for (Reference ref : getReferencesTo(target)) {
                Function f = currentProgram.getFunctionManager().getFunctionContaining(ref.getFromAddress());
                out.println("REF " + ref.getFromAddress() + " type=" + ref.getReferenceType() +
                    " function=" + (f == null ? "<none>" : f.getName() + " @ " + f.getEntryPoint()));
                if (ref.getReferenceType().isWrite() && f != null) {
                    DecompileResults r = d.decompileFunction(f, 120, monitor);
                    if (r.decompileCompleted() && r.getDecompiledFunction() != null)
                        out.println(r.getDecompiledFunction().getC());
                    else out.println("FAILED " + r.getErrorMessage());
                }
            }
            d.dispose();
        }
    }
}
