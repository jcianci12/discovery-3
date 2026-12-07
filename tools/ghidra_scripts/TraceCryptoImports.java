import java.io.*;
import java.util.*;
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import ghidra.program.model.address.Address;

public class TraceCryptoImports extends GhidraScript {
    public void run() throws Exception {
        String path = getScriptArgs()[0];
        try (PrintWriter out = new PrintWriter(new FileWriter(path))) {
            DecompInterface d = new DecompInterface();
            d.openProgram(currentProgram);
            Set<String> decompiled = new HashSet<>();
            SymbolIterator symbols = currentProgram.getSymbolTable().getAllSymbols(true);
            while (symbols.hasNext()) {
                Symbol symbol = symbols.next();
                String name = symbol.getName();
                if (!name.toLowerCase().contains("crypt") &&
                    !name.toLowerCase().contains("main") &&
                    !name.toLowerCase().contains("decrypt") &&
                    !name.toLowerCase().contains("encrypt")) continue;
                out.println("SYMBOL " + name + " @ " + symbol.getAddress() +
                    " source=" + symbol.getSource());
                Address address = symbol.getAddress();
                for (Reference ref : getReferencesTo(address)) {
                    Function f = currentProgram.getFunctionManager().getFunctionContaining(ref.getFromAddress());
                    out.println("  REF " + ref.getFromAddress() + " type=" + ref.getReferenceType() +
                        " function=" + (f == null ? "<none>" : f.getName() + " @ " + f.getEntryPoint()));
                    if (f != null && decompiled.add(f.getEntryPoint().toString())) {
                        DecompileResults r = d.decompileFunction(f, 120, monitor);
                        if (r.decompileCompleted() && r.getDecompiledFunction() != null)
                            out.println(r.getDecompiledFunction().getC());
                        else out.println("FAILED " + r.getErrorMessage());
                    }
                }
            }
            d.dispose();
        }
    }
}
