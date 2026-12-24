import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {refresh} from './programme.mjs';
test('public source counts match independently read inventories',async()=>{
 const get=async path=>JSON.parse(await readFile(new URL(path,import.meta.url),'utf8'));
 const actual=await refresh(async path=>({ok:true,json:()=>get(path)}));
 const systems=await get('../metiers/systems.json'),titan=await get('../titan-catalogue/catalogue.json'),manifest=await get('../titan-next/partition-manifest.json');
 assert.equal(actual.occupations,Object.keys(systems).length);
 assert.equal(actual.descriptions,Object.values(systems).flat().length);
 assert.equal(actual.titan,titan.length);
 assert.equal(actual.domains,manifest.partitions.reduce((n,p)=>n+p.domains,0));
 assert.equal(actual.tested,(await get('../marketplace/public-catalog.json')).products.filter(p=>p.family==='Python'&&p.status==='fixture_tested').length);
 assert.equal(actual.web,(await get('../marketplace/web-inventory-9000.json')).length);
 assert.equal(actual.sites,(await get('../sites/sites.json')).length);
 assert.equal(actual.demos,(await get('../industrial/public-demos-index.json')).demos.length);
 assert.equal(actual.qualification,titan.filter(x=>x.status==='qualification_pending').length);
 assert.equal(actual.collision,titan.filter(x=>x.status==='collision_review').length);
 assert.equal(actual.partitions,manifest.partitions.length);
});
test('failed or malformed source refuses partial refresh',async()=>{
 await assert.rejects(refresh(async()=>({ok:false})));
 await assert.rejects(refresh(async()=>({ok:true,json:async()=>null})));
});
