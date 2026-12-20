// Optional maintainer build. Pages serves this pinned subset of D3 locally.
import { build } from 'esbuild'
import { readFileSync, writeFileSync } from 'node:fs'
const dir = '../../site/vendor/'
const { metafile } = await build({
 entryPoints:['d3.mjs'],outfile:dir+'d3.js',format:'esm',bundle:true,minify:true,
 target:'es2020',metafile:true,banner:{js:'/* D3 · https://d3js.org · see d3-LICENSE.txt. Rebuild in tools/graph. */'},
})
const packages=[...new Set(Object.keys(metafile.inputs).map(p=>p.match(/^node_modules\/([^/]+)/)?.[1]).filter(Boolean))].sort()
const texts = new Map()
for(const pkg of packages) {
 const folder='node_modules/'+pkg+'/'
 const license = readFileSync(folder+'LICENSE','utf8').trim()
 const version = JSON.parse(readFileSync(folder+'package.json','utf8')).version
 if (!texts.has(license)) texts.set(license,[])
 texts.get(license).push(pkg+' '+version)
}
writeFileSync(dir+'d3-LICENSE.txt', [...texts].map(([license,names])=> names.join(', ')+'\n\n'+license+'\n').join('\n'))
