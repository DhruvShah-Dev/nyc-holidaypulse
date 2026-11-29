import {describe,expect,it} from 'vitest';
import {mean,parseBundle,rmse,wape} from './simulationMetrics';

const row={protocol:'recent_data',family:'airport',n:2,actual_sum:30,absolute_error_sum:6,squared_error_sum:20,signed_error_sum:-2};
describe('2026 reporting guards',()=>{
 it('uses summed error and actual demand for WAPE',()=>expect(wape(row)).toBe(20));
 it('keeps missing and zero denominator values unavailable',()=>{
  expect(wape(undefined)).toBeNull();expect(wape({...row,actual_sum:0})).toBeNull();
  expect(wape({...row,n:0})).toBeNull();expect(mean(10,0)).toBeNull();expect(rmse({...row,n:0})).toBeNull();
 });
 it('rejects an unexpected or incomplete export',()=>{
  expect(()=>parseBundle({lineage:{export_version:'unknown'},periods:{}})).toThrow();
  expect(()=>parseBundle({lineage:{export_version:'phase15a1-v1'},periods:{},primary:[]})).toThrow();
  expect(()=>parseBundle({lineage:{export_version:'phase15a1-v1',policy_sha256:'a',predictions_sha256:'b',matched_rows_sha256:'c'},periods:{},primary:[],series:[],horizons:[],monthly:[],coverage:[{protocol:'recent_data',family:'airport',total:0,scored:0,ineligible:0,preflight_rejected:Infinity}],benchmarks:[],comparison_2025:[]})).toThrow();
 });
});
