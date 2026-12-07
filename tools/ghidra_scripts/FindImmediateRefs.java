import java.io.*;
import java.util.*;
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.scalar.Scalar;
public class FindImmediateRefs extends GhidraScript {
 public void run() throws Exception {
  long wanted=getScriptArgs().length>0?Long.parseLong(getScriptArgs()[0],16):0xF405;
  String outPath=getScriptArgs().length>1?getScriptArgs()[1]:"immediate_refs.txt";
  PrintWriter out=new PrintWriter(new FileWriter(outPath));
  DecompInterface d=new DecompInterface(); d.openProgram(currentProgram);
  Set<String> done=new HashSet<>();
  InstructionIterator it=currentProgram.getListing().getInstructions(true);
  while(it.hasNext()&&!monitor.isCancelled()) {
   Instruction ins=it.next(); boolean hit=false;
   for(int op=0;op<ins.getNumOperands();op++) for(Object obj:ins.getOpObjects(op))
    if(obj instanceof Scalar && ((Scalar)obj).getUnsignedValue()==wanted) hit=true;
   if(!hit)continue;
   Function f=currentProgram.getFunctionManager().getFunctionContaining(ins.getAddress());
   out.println("MATCH "+ins.getAddress()+" "+ins.toString()+" FUNCTION "+(f==null?"<none>":f.getName()+" @ "+f.getEntryPoint()));
   if(f!=null&&done.add(f.getEntryPoint().toString())) {
    DecompileResults r=d.decompileFunction(f,60,monitor);
    if(r.decompileCompleted()&&r.getDecompiledFunction()!=null)out.println(r.getDecompiledFunction().getC());
    else out.println("DECOMPILE FAILED "+r.getErrorMessage());
   }
  }
  d.dispose();out.close();
 }
}
