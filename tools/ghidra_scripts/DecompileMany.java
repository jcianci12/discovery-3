import java.io.*;
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;

public class DecompileMany extends GhidraScript {
    public void run() throws Exception {
        String[] args = getScriptArgs();
        if (args.length < 2) throw new IllegalArgumentException("output path followed by one or more addresses");
        try (PrintWriter out = new PrintWriter(new FileWriter(args[0]))) {
            DecompInterface d = new DecompInterface();
            d.openProgram(currentProgram);
            for (int i = 1; i < args.length; i++) {
                Function f = currentProgram.getFunctionManager().getFunctionAt(toAddr(args[i]));
                out.println("\n===== " + args[i] + " : " + (f == null ? "NO FUNCTION" : f.getName()) + " =====");
                if (f == null) continue;
                DecompileResults r = d.decompileFunction(f, 90, monitor);
                if (r.decompileCompleted() && r.getDecompiledFunction() != null) out.println(r.getDecompiledFunction().getC());
                else out.println("DECOMPILE FAILED: " + r.getErrorMessage());
            }
            d.dispose();
        }
    }
}
