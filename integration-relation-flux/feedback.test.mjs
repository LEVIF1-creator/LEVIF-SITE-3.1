import test from 'node:test';
import assert from 'node:assert/strict';
import {createFeedback} from './feedback.mjs';
import {privateBlobStorage,setupFeedback} from './vercel-feedback.mjs';

const origin='https://flux-recette.vercel.app', url=origin+'/api/flux-retour';
const msg='Mon retour client pour le produit FLUX.';
const good=Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZsAAAAASUVORK5CYII=','base64');
const now=new Date('2026-12-06T09:00:00Z');
function fixture(overrides={}){
  const writes=[];
  const h=createFeedback({enabled:true,environment:'preview',branch:'recette-relation-flux',origin,storage:{async write(ref,entry){writes.push([ref,entry]);}},clock:()=>now,...overrides});
  const form=(replacements={})=>{
    const f=new FormData();
    for(const [k,v] of Object.entries({comment:msg,website:'',...replacements}))if(v!==null)f.set(k,v);
    return f;
  };
  const submit=(f=form(),header={},target=url)=>h(new Request(target,{method:'POST',headers:{origin,'sec-fetch-site':'same-origin',...header},body:f}));
  return {h,writes,form,submit};
}
test('écrit un commentaire privé, sans afficher ni renvoyer les données saisies',async()=>{
  const {submit,form,writes}=fixture();
  const r=await submit(form({email:'client@example.test',product:'f01'}));
  assert.equal(r.status,201);assert.equal(r.headers.get('cache-control'),'private, no-store');assert.equal(r.headers.get('access-control-allow-origin'),null);
  const out=await r.json();assert.deepEqual(Object.keys(out),['ok','reference']);assert.match(out.reference,/^FLX-[A-F0-9]{24}$/);
  assert.deepEqual(writes,[[out.reference,{version:1,receivedAt:now.toISOString(),comment:msg,email:'client@example.test',product:'f01'}]]);
});
test('photo PNG conservée dans un unique enregistrement, sans nom de fichier',async()=>{
  const {submit,form,writes}=fixture();
  const f=form();f.set('photo',new Blob([good],{type:'image/png'}),'adresse-privee.png');
  assert.equal((await submit(f)).status,201);
  const record=writes[0][1];assert.equal(record.attachment.type,'image/png');
  assert.deepEqual(Buffer.from(record.attachment.data,'base64'),good);
  assert.equal(JSON.stringify(record).includes('adresse-privee.png'),false);
});
test('refuse extension trompeuse, SVG, photo vide et répétitions',async()=>{
  const {submit,form,writes}=fixture();
  for(const [bytes,mime,status] of [[Buffer.from('<svg></svg>'),'image/png',415],[good,'image/svg+xml',415],[Buffer.alloc(0),'image/jpeg',400]]){
    const f=form();f.set('photo',new Blob([bytes],{type:mime}),'x.jpg');
    assert.equal((await submit(f)).status,status);
  }
  const f=form();f.append('comment','un autre message');assert.equal((await submit(f)).status,400);
  assert.equal(writes.length,0);
});
test('taille refusée avec ou sans Content-Length, avant tout enregistrement',async()=>{
  const {submit,form,writes}=fixture();
  const big=form();big.set('photo',new Blob([Buffer.alloc(2_000_001)],{type:'image/jpeg'}),'x.jpg');
  assert.equal((await submit(big)).status,413);
  const huge=Buffer.alloc(2_100_000);
  const stream=new ReadableStream({start(c){c.enqueue(huge);c.close();}});
  const r=await fixture().h(new Request(url,{method:'POST',headers:{origin,'content-type':'multipart/form-data; boundary=ouch'},duplex:'half',body:stream}));
  assert.equal(r.status,413);assert.equal(writes.length,0);
});
test('requêtes croisées ou préversion inattendue non autorisées',async()=>{
  const {h,submit,form,writes}=fixture();
  assert.equal((await submit(form(),{origin:'https://ailleurs.vercel.app'})).status,403);
  assert.equal((await submit(form(),{'sec-fetch-site':'same-site'})).status,403);
  assert.equal((await submit(form(),{},'https://ailleurs.vercel.app/api/flux-retour')).status,403);
  assert.equal((await h(new Request(url))).status,405);assert.equal(writes.length,0);
});
test('production, mauvaise branche, feature absente, mauvais hôte : fermé',async()=>{
  for(const config of [{environment:'production'},{branch:'main'},{enabled:false},{origin:'https://levif-art.fr'},{origin:'https://flux-recette.vercel.app:8443'}]){
    const f=fixture(config);assert.equal((await f.submit()).status,503);assert.equal(f.writes.length,0);
  }
  const handler=setupFeedback({});
  assert.equal((await handler(new Request(url))).status,503);
});
test('validation commentaire, e-mail, référence, honeypot',async()=>{
  const {submit,form,writes}=fixture();
  for(const field of [{comment:'Court'},{comment:'x'.repeat(2001)},{email:'x@@a.test'},{product:'../../p'},{website:'spam'},{tresor:'x'}]){
    assert.equal((await submit(form(field))).status,400);
  }
  assert.equal(writes.length,0);
});
test('erreur stockage : aucune fausse confirmation ni fuite interne',async()=>{
  const {submit}=fixture({storage:{async write(){throw Error('SECRET-ne-jamais-afficher');}}});
  const r=await submit();assert.equal(r.status,503);assert.equal((await r.text()).includes('SECRET'),false);
});
test('adaptateur dédié : privé, TTL 30 jours et protection contre écrasement',async()=>{
  const calls=[];
  const blob='https://teststore.private.blob.vercel-storage.com';
  const token='vercel_blob_rw_TestStore_notarealsecret';
  const adapter=privateBlobStorage(token,blob,async()=>({async put(path,body,options){
    calls.push({path,body,options});return {pathname:path,url:blob+'/'+path};
  }}));
  assert.ok(adapter);assert.equal(privateBlobStorage(token,'https://autre.private.blob.vercel-storage.com'),undefined);
  assert.equal(privateBlobStorage(token,'https://teststore.public.blob.vercel-storage.com'),undefined);
  await adapter.write('FLX-AABBCCDDEE00112233445566',{comment:msg});
  assert.equal(calls.length,1);const c=calls[0];
  assert.equal(c.path,'feedback-preview/FLX-AABBCCDDEE00112233445566.json');
  assert.equal(c.options.access,'private');assert.equal(c.options.ttlDays,30);assert.equal(c.options.allowOverwrite,false);
});

const small={"jpeg": "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/2wBDAQkJCQwLDBgNDRgyIRwhMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjL/wAARCAADAAMDASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwDxyiiivdOA/9k=", "webp": "UklGRjQAAABXRUJQVlA4ICgAAACQAQCdASoDAAMAAUAmJaACdLoAA5gA/vtV4/8Q50OdDmYz5vse0wAA"};

test('vrais JPEG et WebP acceptés, conteneur simulé ou dimensions PNG démesurées refusés',async()=>{
  for(const [suffix,base64] of Object.entries(small)){
    const {submit,form,writes}=fixture();
    const f=form();f.set('photo',new Blob([Buffer.from(base64,'base64')],{type:'image/'+suffix}),'x.'+suffix);
    assert.equal((await submit(f)).status,201);assert.equal(writes.length,1);
  }
  const tooWide=Buffer.from(good);tooWide.writeUInt32BE(12001,16);
  for(const [bytes,mime] of [[tooWide,'image/png'],[Buffer.from('ffd8ff000000000000ffd9','hex'),'image/jpeg']]){
    const {submit,form,writes}=fixture();
    const f=form();f.set('photo',new Blob([bytes],{type:mime}),'bad');
    assert.equal((await submit(f)).status,415);assert.equal(writes.length,0);
  }
});
