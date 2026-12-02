import {describe,expect,it} from 'vitest';
import {newYorkToday,validateSnapshot} from './Prospective';

const series=['jfk_pickup','jfk_dropoff','lga_pickup','lga_dropoff','mta_225','mta_607','mta_610','mta_611'];
const issued='2026-12-02T14:05:00Z';
const rows=series.flatMap(series_id=>Array.from({length:7},(_,i)=>({series_id,horizon:i+1,target_date:`2026-12-${String(i+3).padStart(2,'0')}`,point_forecast:100+i,target_unit:series_id.startsWith('mta_')?'estimated_subway_entries':'recorded_yellow_taxi_trips',method:'B1',reference_service_date:'2026-11-20'})));
const snapshot={schema_version:1,status:'ISSUED',issuance_id:'issue-test',issued_at_utc:issued,convention:'prospective_next_full_day_v1',interval_status:'unavailable',rows};

describe('prospective public view contract',()=>{
 it('keeps New York date across a UTC boundary',()=>{
  expect(newYorkToday(new Date('2026-12-03T03:00:00Z'))).toBe('2026-12-02');
 });
 it('accepts an exact eight-series seven-day grid',()=>{
  expect(validateSnapshot(snapshot).rows).toHaveLength(56);
 });
 it('rejects duplicate and altered targets',()=>{
  expect(()=>validateSnapshot({...snapshot,rows:[...rows.slice(0,55),rows[0]]})).toThrow();
  expect(()=>validateSnapshot({...snapshot,rows:[{...rows[0],target_date:'2026-12-02'},...rows.slice(1)]})).toThrow();
 });
});
