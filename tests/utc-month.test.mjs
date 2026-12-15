import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {utcMonth,mergeEvents,metrics,snapshotEvents,csv} from '../src/model.js';

const fixture=JSON.parse(readFileSync(new URL('../examples/operations.events.json',import.meta.url)))[0];

for(const [timestamp,expected] of [
 ['2026-12-01T00:30:00+02:00','2026-11'],
 ['2026-11-30T23:30:00-05:00','2026-12'],
 ['2027-01-01T00:15:00+05:30','2026-12'],
 ['2026-12-31T23:45:00-03:30','2027-01'],
 ['2026-12-01T00:00:00Z','2026-12'],
 ['2026-11-30T23:59:59.999Z','2026-11'],
 ['2026-12-15T12:00:00-05:00','2026-12'],
 ['2028-03-01T00:15:00+01:00','2028-02'],
]){
 test(`clasifica ${timestamp} en el mes UTC ${expected}`,()=>{
  assert.equal(utcMonth(timestamp),expected);
 });
}

test('instantes equivalentes comparten mes sin alterar importación, indicadores ni exportación',()=>{
 const timestamps=['2026-12-01T00:30:00+02:00','2026-11-30T17:30:00-05:00','2026-11-30T22:30:00Z'];
 const events=timestamps.map((timestamp,index)=>{
  const event=structuredClone(fixture);
  event.event_id=`aaaaaaaa-aaaa-4aaa-8aaa-${String(index+1).padStart(12,'0')}`;
  event.data.id=`bbbbbbbb-bbbb-4bbb-8bbb-${String(index+1).padStart(12,'0')}`;
  event.data.created_at=timestamp;
  // Creation month, rather than the later update or ingestion month, drives the filter.
  event.occurred_at=event.data.updated_at='2027-01-15T12:00:00Z';
  event.data.status='completed';
  event.data.amount_cents=(index+1)*100;
  return event;
 });
 const before=structuredClone(events);
 const rows=mergeEvents([],events);
 assert.deepEqual([...new Set(rows.map(row=>utcMonth(row.created_at)))],['2026-11']);
 const visible=rows.filter(row=>utcMonth(row.created_at)==='2026-11');
 assert.equal(visible.length,3);
 assert.equal(metrics(visible).value_cents,600);
 assert.equal(rows.filter(row=>utcMonth(row.created_at)==='2026-12').length,0);
 const exported=snapshotEvents(rows);
 assert.deepEqual(exported.map(event=>event.data.created_at),timestamps);
 assert.deepEqual(mergeEvents(rows,exported),rows);
 for(const timestamp of timestamps)assert.ok(csv(visible).includes(timestamp));
 assert.deepEqual(events,before);
});
