import {test} from 'node:test';
import assert from 'node:assert/strict';
import {estimate,canTransition} from './admin-core.mjs';
test('50 hours and deposit',()=>assert.deepEqual(estimate({hours:50,rateCents:3000,materialsCents:20000,depositBps:3000}),{labor:150000,cost:170000,net:170000,tax:0,total:170000,deposit:51000,balance:119000,margin:0}));
test('margin on sale price',()=>assert.equal(estimate({hours:1,rateCents:8000,marginBps:2000}).net,10000));
test('tax and deposit',()=>assert.equal(estimate({hours:1,rateCents:10000,taxBps:2000,depositBps:5000}).balance,6000));
test('reject invalid amounts',()=>{assert.throws(()=>estimate({hours:-1,rateCents:1}));assert.throws(()=>estimate({hours:1,rateCents:1,marginBps:10000}));assert.throws(()=>estimate({hours:1,rateCents:1,depositBps:10001}))});
test('workflow',()=>{assert.equal(canTransition('draft','quoted'),true);assert.equal(canTransition('draft','delivered'),false);assert.equal(canTransition('closed','draft'),false)});
