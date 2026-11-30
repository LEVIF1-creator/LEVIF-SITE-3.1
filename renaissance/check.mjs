import {readFileSync,existsSync} from 'node:fs';
import {resolve,dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
import assert from 'node:assert/strict';
const root=dirname(fileURLToPath(import.meta.url));
for(const file of ['prototype.html','orientation.html','admin-preview.html','flux-explorer.html','discovery.html']){
 const html=readFileSync(resolve(root,file),'utf8');
 assert.match(html,/<html lang="fr"/);
 assert.match(html,/name="viewport"/);
 assert.match(html,/noindex/);
 for(const m of html.matchAll(/(?:href|src)=["']([^"'#]+)["']/g)){
 const target=m[1];if(/^(https?:|mailto:|data:)/.test(target))continue;
 assert.ok(existsSync(resolve(root,target)),file+': missing '+target);
 }
}
for(const target of ['../galerie.html','../commande.html','../projet-le-chat.html','../index-beb.html','../index-yossi.html','../catalogue-flux.html','../images/mascotte/media-9.jpg','admin-core.mjs','site-config.mjs','refinement.css'])assert.ok(existsSync(resolve(root,target)),target);
console.log('Static checks passed; dynamic links, anchors and browser behavior require separate testing.');
