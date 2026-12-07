import {readdir,readFile,writeFile,mkdir,cp,rm} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {stripTypeScriptTypes} from 'node:module';
const root=fileURLToPath(new URL('../',import.meta.url));
const output=path.join(root,'dist');
await rm(output,{recursive:true,force:true});
await mkdir(output,{recursive:true});
await cp(path.join(root,'public'),output,{recursive:true,filter:s=>!['reference','art','.gitkeep'].includes(path.basename(s))});
for(const name of ['index.html','style.css'])await cp(path.join(root,name),path.join(output,name));
async function compile(dir,out){
  await mkdir(out,{recursive:true});
  for(const f of await readdir(dir,{withFileTypes:true})){
    if(f.isDirectory()){await compile(path.join(dir,f.name),path.join(out,f.name));continue;}
    if(!f.name.endsWith('.ts'))continue;
    const js=stripTypeScriptTypes(await readFile(path.join(dir,f.name),'utf8'),{mode:'transform',sourceMap:false})
      .replace(/(\bfrom\s*['"][.][^'"]*)\.ts(['"])/g,'$1.js$2')
      .replace(/(\bimport\s*['"][.][^'"]*)\.ts(['"])/g,'$1.js$2');
    await writeFile(path.join(out,f.name.replace(/\.ts$/,'.js')),js);
  }
}
await compile(path.join(root,'src'),path.join(output,'js'));
console.log('Built static game in dist/');
