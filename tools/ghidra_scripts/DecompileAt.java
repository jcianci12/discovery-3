import java.io.*;
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
public class DecompileAt extends GhidraScript {
 public void run() throws Exception {
  String addr=getScriptArgs()[0]; String path=getScriptArgs()[1];
  Function f=currentProgram.getFunctionManager().getFunctionAt(toAddr(addr));
  PrintWriter out=new PrintWriter(new FileWriter(path));
  if(f==null){out.println("No function at "+addr);} else {
   out.println(f.getName()+" @ "+f.getEntryPoint());
   DecompInterface d=new DecompInterface(); d.openProgram(currentProgram);
   DecompileResults r=d.decompileFunction(f,60,monitor);
   if(r.decompileCompleted()&&r.getDecompiledFunction()!=null)out.println(r.getDecompiledFunction().getC());else out.println(r.getErrorMessage());d.dispose();
  }
  out.close();
 }
}
