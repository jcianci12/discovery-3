import java.io.*;
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.address.Address;
import ghidra.program.model.symbol.Reference;

public class DecompileCallers extends GhidraScript {
    public void run() throws Exception {
        String[] args = getScriptArgs();
        Address target = toAddr(args[0]);
        String path = args[1];
        try (PrintWriter out = new PrintWriter(new FileWriter(path))) {
            DecompInterface d = new DecompInterface();
            d.openProgram(currentProgram);
            for (Reference ref : getReferencesTo(target)) {
                Function f = currentProgram.getFunctionManager().getFunctionContaining(ref.getFromAddress());
                out.println("REF " + ref.getFromAddress() + " FROM " + (f == null ? "<none>" : f.getName() + " @ " + f.getEntryPoint()));
                if (f != null) {
                    DecompileResults r = d.decompileFunction(f, 120, monitor);
                    if (r.decompileCompleted() && r.getDecompiledFunction() != null)
                        out.println(r.getDecompiledFunction().getC());
                    else out.println("DECOMPILE FAILED " + r.getErrorMessage());
                }
            }
            d.dispose();
        }
    }
}
