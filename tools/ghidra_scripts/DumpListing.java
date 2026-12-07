import java.io.*;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.address.Address;

public class DumpListing extends GhidraScript {
    public void run() throws Exception {
        String[] args = getScriptArgs();
        Address center = toAddr(args[0]);
        int before = args.length > 1 ? Integer.parseInt(args[1]) : 48;
        int after = args.length > 2 ? Integer.parseInt(args[2]) : 48;
        String path = args.length > 3 ? args[3] : "listing.txt";
        Address start = center.subtract(before);
        Address end = center.add(after);
        try (PrintWriter out = new PrintWriter(new FileWriter(path))) {
            Listing listing = currentProgram.getListing();
            InstructionIterator it = listing.getInstructions(start, true);
            while (it.hasNext()) {
                Instruction ins = it.next();
                if (ins.getAddress().compareTo(end) > 0) break;
                out.println(ins.getAddress() + "  " + ins);
            }
        }
    }
}
