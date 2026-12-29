// node render.cjs WORKER WORKERS SCALE OUT [frames comma list for stills]
const {chromium}=require("playwright"),fs=require("fs");const [w,n,scale,out,list]=process.argv.slice(2);
(async()=>{const b=await chromium.launch({args:["--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader","--ignore-gpu-blocklist"]});const p=await b.newPage({viewport:{width:1920,height:1080}});
p.on("pageerror",e=>console.log("ERR",e.message));
const f=fs.readFileSync("node_modules/@fontsource-variable/inter/files/inter-latin-wght-normal.woff2").toString("base64"),f2=fs.readFileSync("node_modules/@fontsource-variable/inter/files/inter-latin-ext-wght-normal.woff2").toString("base64");
await p.setContent(`<style>@font-face{font-family:Inter;font-weight:100 900;src:url(data:font/woff2;base64,${f2})}@font-face{font-family:Inter;font-weight:100 900;src:url(data:font/woff2;base64,${f});unicode-range:U+0000-00FF,U+2000-206F}</style><body style='margin:0;font-family:Inter'>x₂°</body>`);
await p.addScriptTag({path:"film.out.js"});const J=f=>JSON.parse(fs.readFileSync(require("path").join(process.env.DEMO||".",f))),d={...J("film.json"),net:J("../weights/controller.json"),trace:J("../results/trace.json")};await p.evaluate(([d,s])=>Film.init(d,s),[d,+scale]);
const N=92*24,fr=list?list.split(",").map(t=>Math.round(t*24)):Array.from({length:N},(_,i)=>i).filter(i=>Math.floor(i/24)%n==w);
fs.mkdirSync(out,{recursive:true});const t0=Date.now();let k=0;
for(const i of fr){const o=`${out}/${String(i).padStart(5,"0")}.jpg`;if(!list&&fs.existsSync(o)){continue}const u=await p.evaluate(([i,c])=>Film.frame(i,24,c).toDataURL("image/jpeg",.93),[i,!!process.env.CLEAN]);fs.writeFileSync(o,Buffer.from(u.split(",")[1],"base64"));if(++k%60==0||list&&k==fr.length)console.log(w,i,((Date.now()-t0)/k|0)+"ms/frame")}
await b.close()})();
