import java.io.*;
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;

public class DecompileContaining extends GhidraScript {
    public void run() throws Exception {
        String[] args = getScriptArgs();
        DecompInterface decompiler = new DecompInterface();
        decompiler.openProgram(currentProgram);
        for (int i = 0; i + 1 < args.length; i += 2) {
            String address = args[i];
            String path = args[i + 1];
            var target = toAddr(address);
            Function function = currentProgram.getFunctionManager().getFunctionContaining(target);
            if (function == null) function = currentProgram.getFunctionManager().getFunctionAt(target);
            try (PrintWriter out = new PrintWriter(new FileWriter(path))) {
                out.println("Target " + target);
                if (function == null) {
                    out.println("No function contains target");
                    continue;
                }
                out.println(function.getName() + " @ " + function.getEntryPoint());
                DecompileResults result = decompiler.decompileFunction(function, 120, monitor);
                if (result.decompileCompleted() && result.getDecompiledFunction() != null)
                    out.println(result.getDecompiledFunction().getC());
                else out.println("DECOMPILE FAILED " + result.getErrorMessage());
            }
        }
        decompiler.dispose();
    }
}
