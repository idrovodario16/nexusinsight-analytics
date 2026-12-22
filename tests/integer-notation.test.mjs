import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {batchSchema,mergeEvents,snapshotEvents} from '../src/model.js';

test('the existing web contract accepts integral decimal and exponent notation',()=>{
 const fixture=JSON.parse(readFileSync(new URL('../examples/operations.events.json',import.meta.url)))[0];
 const event=structuredClone(fixture);
 event.data.amount_cents='__AMOUNT__';event.data.revision='__REVISION__';
 const wire=JSON.stringify([event]).replace('"__AMOUNT__"','1000.0').replace('"__REVISION__"','2e0');
 const parsed=batchSchema.parse(JSON.parse(wire));
 assert.equal(parsed[0].data.amount_cents,1000);
 assert.equal(parsed[0].data.revision,2);
 const rows=mergeEvents([],parsed);
 assert.deepEqual(mergeEvents(rows,snapshotEvents(rows)),rows);
 for(const field of ['amount_cents','revision']){
  for(const value of [true,false,'1',1.5]){
   const invalid=structuredClone(parsed[0]);invalid.data[field]=value;
   assert.throws(()=>mergeEvents(rows,[parsed[0],invalid]));
   assert.equal(rows.length,1);assert.equal(rows[0].revision,2);
  }
 }
});
