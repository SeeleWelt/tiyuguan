"""Create a local, double-clickable viewer. No model data is sent off-device."""
from pathlib import Path
import base64
import json

root=Path('web')
def read(name):
    return (root/name).read_text()
page=read('index.html').split('<script type="module"')[0]
page=page.replace('<link rel="stylesheet" href="style.css">','<style>'+read('style.css')+'</style>')
page=page.replace('href="mark.svg"','href="data:image/svg+xml;base64,'+base64.b64encode((root/'mark.svg').read_bytes()).decode()+'"')
page=page.replace('src="mark.svg"','src="data:image/svg+xml;base64,'+base64.b64encode((root/'mark.svg').read_bytes()).decode()+'"')
page=page.replace('href="data/','href="web/data/')
# Fixed-size chunks avoid giant script literals and large intermediate binary strings.
with open('体育馆.html','w') as dst:
    dst.write(page)
    for n in [900000,2800000,6200000]:
        with (root/f'data/{n}.bin').open('rb') as fp:
            while chunk:=fp.read(3*1024*1024):
                dst.write(f'<script type="application/octet-stream" class="tier{n}">')
                dst.write(base64.b64encode(chunk).decode())
                dst.write('</script>')
    dst.write('<script type="module">')
    for module in ['renderer.js','physics.js']:
        dst.write(read(module).replace('export function ','function ').replace('export const ','const ')+chr(10))
    app=read('app.js')
    app=app[app.index('const $ '):] if 'const $ ' in app else app[app.index('const $='):]
    app=app[:app.index('async function get(')]+'''async function get(url){
       if(url==='shots.json')return {json:()=>SHOTS};
       if(url==='data/objects.json')return {json:()=>(META)};
       const nodes=Array.from(document.querySelectorAll('.tier'+parseInt(url.split('/')[1])));
       const blocks=nodes.map(n=>n.textContent),size=blocks.reduce((v,b)=>v+b.length*3/4,0);
       const result=new Uint8Array(size);let j=0;
       for(const block of blocks){const bytes=atob(block);for(let k=0;k<bytes.length;k++)result[j++]=bytes.charCodeAt(k)}
       return {arrayBuffer:()=>result.buffer.slice(0,j)}
    }
    '''.replace('SHOTS',read('shots.json')).replace('META',read('data/objects.json'))+app[app.index('async function load('):]
    dst.write(app+'</script></body></html>')
