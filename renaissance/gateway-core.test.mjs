import test from 'node:test';
import assert from 'node:assert/strict';
import {createGateway} from './gateway-core.mjs';
const origin='https://example.test';
const valid={nom:'Test',email:'test@example.test',description:'Projet fictif'};
function setup(allow=true,status=200){let calls=[];const gateway=createGateway({webhook:'https://hook.eu1.make.com/fake',origin,limit:async()=>allow,send:async(url,opts)=>{calls.push(JSON.parse(opts.body));return {ok:status===200}}});return {gateway,calls}}
const request=(body=valid,headers={},method='POST')=>new Request(origin+'/api/commande',{method,headers:{origin,'content-type':'application/json',...headers},...(method==='POST'?{body:JSON.stringify(body)}:{})});
for(const [name,req,allow,expected] of [
 ['method',()=>request(valid,{},'GET'),true,405],
 ['origin',()=>request(valid,{origin:'https://other.test'}),true,403],
 ['rate limit',()=>request(),false,429],
 ['media type',()=>request(valid,{'content-type':'text/plain'}),true,415],
 ['oversize',()=>request({...valid,description:'x'.repeat(17000)}),true,413],
 ['invalid email',()=>request({...valid,email:'invalid'}),true,400],
 ['empty name',()=>request({...valid,nom:' '}),true,400],
 ['invalid field',()=>request({...valid,format:123}),true,400],
 ['array',()=>request([]),true,400]
])test(name,async()=>{const {gateway,calls}=setup(allow);assert.equal((await gateway(req(),'test-client')).status,expected);assert.equal(calls.length,0)});
test('valid payload and field filtering',async()=>{const {gateway,calls}=setup();assert.equal((await gateway(request({...valid,secret:'ignored',source:'spoof'}),'test-client')).status,200);assert.equal(calls.length,1);assert.equal(calls[0].source,'site Carickat');assert.equal('secret' in calls[0],false)});
test('upstream failure',async()=>{const {gateway}=setup(true,500);assert.equal((await gateway(request(),'test-client')).status,502)});
