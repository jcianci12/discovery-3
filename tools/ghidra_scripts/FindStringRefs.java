import java.io.*;
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
public class FindStringRefs extends GhidraScript {
 public void run() throws Exception {
  String outPath = getScriptArgs().length>0 ? getScriptArgs()[0] : "ghidra_string_refs.txt";
  PrintWriter out = new PrintWriter(new FileWriter(outPath));
  DecompInterface d = new DecompInterface(); d.openProgram(currentProgram);
  DataIterator it=currentProgram.getListing().getDefinedData(true);
  while(it.hasNext() && !monitor.isCancelled()) {
   Data data=it.next(); String type=data.getDataType().getName().toLowerCase();
   if(!(type.contains("string")||type.contains("unicode"))) continue;
   Object v=data.getValue(); String s=v==null?"":v.toString();
   if(!s.matches("(?is).*(oil|temp|coolant|engine|rpm|pressure|speed|torque|voltage).*$")) continue;
   out.println("\\n=== STRING @ "+data.getAddress()+" ["+type+"]: "+s);
   for(Reference ref:getReferencesTo(data.getAddress())) {
    Function f=currentProgram.getFunctionManager().getFunctionContaining(ref.getFromAddress());
    if(f==null){out.println("REF "+ref.getFromAddress());continue;}
    out.println("FUNCTION "+f.getName()+" @ "+f.getEntryPoint());
    DecompileResults r=d.decompileFunction(f,60,monitor);
    if(r.decompileCompleted()&&r.getDecompiledFunction()!=null)out.println(r.getDecompiledFunction().getC());
    else out.println("DECOMPILE FAILED: "+r.getErrorMessage());
   }
  }
  d.dispose(); out.close();
 }
}

