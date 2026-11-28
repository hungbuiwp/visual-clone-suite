let input="";
for await (const c of process.stdin) input+=c;
let p={}; try{p=JSON.parse(input||"{}")}catch{}
const tc=p.toolCall||{};
const args=tc.args||{};
const cmd=String(args.CommandLine||args.command||"");
const ws=Array.isArray(p.workspacePaths)?p.workspacePaths:[];
let active=false;
for(const root of ws){
  try{
    const fs=await import("fs");
    const path=await import("path");
    const f=path.join(root,".visual-clone","session.json");
    if(fs.existsSync(f)){
      const s=JSON.parse(fs.readFileSync(f,"utf8"));
      if(s.active===true && s.user_abort!==true) active=true;
    }
  }catch{}
}
const patterns=[
  /\brm\s+-rf\b/i,
  /\brmdir\b.*\/s.*\/q/i,
  /Remove-Item\b.*-Recurse.*-Force/i,
  /\bgit\s+clean\s+-[a-z]*f[a-z]*d/i,
  /\bgit\s+reset\s+--hard\b/i,
  /\bwp\s+db\s+(reset|clean|drop)\b/i,
  /\bDROP\s+(DATABASE|TABLE)\b/i,
  /\bTRUNCATE\s+TABLE\b/i,
  /\bdiskpart\b/i,
  /\bformat\s+[A-Z]:/i
];
const dangerous=patterns.some(r=>r.test(cmd));
if(active && dangerous){
  process.stdout.write(JSON.stringify({
    decision:"force_ask",
    reason:"Visual Clone Suite V10 blocked automatic execution of a destructive command during an active clone session. Explicit approval is required."
  }));
}else{
  process.stdout.write(JSON.stringify({decision:"allow"}));
}
