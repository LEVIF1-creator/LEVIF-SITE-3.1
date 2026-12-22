import test from 'node:test';
import assert from 'node:assert/strict';
import {run} from './encrypted_cli_v14.mjs';
test('explicit opt-in and valid secret required',async()=>{
 const args=['a','b','c','SKU','v1'];
 await assert.rejects(run(args,{}),/disabled/);
 await assert.rejects(run(args,{FLUX_ENCRYPTED_STAGING_ENABLED:'true'}),/master/);
 await assert.rejects(run([],{}),/Usage/);
});
