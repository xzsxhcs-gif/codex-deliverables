// Produce a shareable file that also works when the receiver has no static server.
import {readFile,writeFile,mkdir} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
const root=fileURLToPath(new URL('../',import.meta.url)),dist=path.join(root,'dist');
const target=path.resolve(process.argv[2]||path.join(root,'release','Pirate-Coin-Play.html'));
const types={'.png':'image/png','.webp':'image/webp','.woff2':'font/woff2','.mp3':'audio/mpeg','.ogg':'audio/ogg','.wav':'audio/wav','.js':'text/javascript'};
const uri=(type,bytes)=>'data:'+type+';base64,'+Buffer.from(bytes).toString('base64');
const local=new Map();
async function asset(name){
  const relative=name.replace(/^\.\//,'');
  if(!local.has(relative))local.set(relative,uri(types[path.extname(relative)],await readFile(path.join(dist,relative))));
  return local.get(relative);
}
const cache=new Map();
async function moduleURL(file){
  if(cache.has(file))return cache.get(file);
  let source=await readFile(file,'utf8');
  const imports=[...source.matchAll(/\bfrom\s*(['"])(\.{1,2}\/[^'"]+\.js)\1/g)];
  for(const m of imports){const child=await moduleURL(path.resolve(path.dirname(file),m[2]));source=source.replace(m[0],()=> 'from "'+child+'"');}
  const url=uri('text/javascript',source);cache.set(file,url);return url;
}
let html=await readFile(path.join(dist,'index.html'),'utf8');
let css=await readFile(path.join(dist,'style.css'),'utf8');
for(const m of [...css.matchAll(/url\(['"]?(\.\/assets\/[^'")]+)['"]?\)/g)]){const a=await asset(m[1]);css=css.replace(m[0],()=> 'url("'+a+'")');}
for(const m of [...html.matchAll(/(?:src|href)="(\.\/assets\/[^"]+)"/g)]){const a=await asset(m[1]);html=html.replace(m[0],()=>m[0].replace(m[1],a));}
const manifest=JSON.parse(await readFile(path.join(dist,'assets/manifests/ASSET_MANIFEST.json'),'utf8'));
for(const entry of [...Object.values(manifest.images),...Object.values(manifest.music)]){if(entry.path&&entry.status!=='pending')entry.path=await asset(entry.path);}
const license=await readFile(path.join(dist,'assets/fonts/OFL.txt'),'utf8');
html=html.replace('<link rel="stylesheet" href="./style.css">',()=>'<style>/* '+license+' */\n'+css+'</style>');
const script=await moduleURL(path.join(dist,'js/main.js'));
html=html.replace('<script type="module" src="./js/main.js"></script>',()=>'<script type="application/json" id="assetpack">'+JSON.stringify(manifest).replace(/</g,'\\u003c')+'</script>\n<script type="module" src="'+script+'"></script>');
await mkdir(path.dirname(target),{recursive:true});await writeFile(target,html);
console.log('Wrote '+path.basename(target)+' ('+Buffer.byteLength(html)+' bytes).');

