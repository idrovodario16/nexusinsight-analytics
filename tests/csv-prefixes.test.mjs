import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {csv,mergeEvents,snapshotEvents} from '../src/model.js';

const fixture=JSON.parse(readFileSync(new URL('../examples/operations.events.json',import.meta.url)))[0];
const quote=value=>'"'+String(value).replaceAll('"','""')+'"';
const fields=['id','title','sector','status','amount_cents','revision','created_at'];

for(const [name,prefix] of [
 ['equals','='],['plus','+'],['minus','-'],['at','@'],['tab','\t'],['CR','\r'],['LF','\n'],
 ['full-width equals','＝'],['full-width plus','＋'],['full-width minus','－'],['full-width at','＠'],
])test(`CSV prefixes ${name} with a literal apostrophe`,()=>{
 const row={...fixture.data,title:prefix+'1+1'};
 const before=structuredClone(row);
 const expected=fields.map(field=>quote(field==='title'?"'"+row.title:row[field])).join(',');
 assert.equal(csv([row]),fields.join(',')+'\r\n'+expected);
 assert.deepEqual(row,before);
});

test('CSV keeps quotes, separators and embedded newlines inside their original field',()=>{
 for(const title of ['＋1+1",=2+2;@SUM(1)','Texto, con "comillas"; y\nsalto de línea','Árbol y repuestos 2026']){
  const row={...fixture.data,title};
  const exportedTitle=/^[＋]/.test(title)?"'"+title:title;
  assert.equal(csv([row]),fields.join(',')+'\r\n'+fields.map(field=>quote(field==='title'?exportedTitle:row[field])).join(','));
 }
});

test('valid imported full-width titles are guarded only in CSV, preserving JSON and revision',()=>{
 const event=structuredClone(fixture);
 event.data.title='＝1+1';event.data.revision=3;
 const before=structuredClone(event);
 const rows=mergeEvents([],[event]);
 assert.equal(rows[0].title,event.data.title);
 assert.ok(csv(rows).includes(quote("'"+event.data.title)));
 const exported=snapshotEvents(rows);
 assert.equal(exported[0].data.title,event.data.title);
 assert.equal(exported[0].data.revision,3);
 assert.deepEqual(mergeEvents(rows,exported),rows);
 assert.deepEqual(event,before);
});
