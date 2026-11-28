let input="";
for await (const c of process.stdin) input+=c;
let p={}; try{p=JSON.parse(input||"{}")}catch{}
const tc=p.toolCall||{}, a=tc.args||{};
const candidates=[
  a.TargetFile,
  ...(Array.isArray(a.ReplacementChunks)?a.ReplacementChunks.map(x=>x?.TargetFile):[])
].filter(Boolean).map(String);
const protectedPath=candidates.find(x=>
  /[\\\/]wp-content[\\\/]themes[\\\/]flatsome[\\\/]/i.test(x) ||
  /[\\\/]wp-admin[\\\/]/i.test(x) ||
  /[\\\/]wp-includes[\\\/]/i.test(x) ||
  /[\\\/]\.visual-clone[\\\/](reference|baseline)[\\\/]/i.test(x)
);
if(protectedPath){
  process.stdout.write(JSON.stringify({
    decision:"force_ask",
    reason:`Visual Clone Suite V10 protects parent-theme/core/reference files from silent edits: ${protectedPath}`
  }));
}else{
  process.stdout.write(JSON.stringify({decision:"allow"}));
}
