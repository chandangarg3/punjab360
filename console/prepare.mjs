// Copy only public brand assets into the isolated shell. Never build into the public site.
import { mkdirSync, copyFileSync, existsSync, readFileSync, writeFileSync } from 'node:fs';
const release = existsSync('../desk/controls.json');
const dir = release ? '../dist/assets/' : '../assets/';
mkdirSync('public/brand', {recursive:true});
for (const file of ['mark.svg','apple-touch-icon.png','manrope.woff2','notosansgurmukhi.woff2','sourceserif4.woff2']) {
  copyFileSync(dir+file, 'public/brand/'+file);
}
const controls=JSON.parse(readFileSync(release ? '../desk/controls.json' : '../deployment/cloud/controls.json','utf8'));
mkdirSync('.build',{recursive:true});
writeFileSync('.build/pause.json', JSON.stringify({snapshot: typeof controls.pause==='boolean'?controls.pause:null}));
