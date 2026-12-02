import {describe,expect,it} from 'vitest';
import {calendarRows,demandStats,type Daily} from './demandData';
const row=(date:string,actual:number|null,prediction:number|null,status='scored'):Daily=>({protocol:'recent_data',series_id:'jfk_pickup',target_date:date,forecast_origin:'2026-01-01',horizon:7,actual,prediction,label_eligible:status!=='label_ineligible',eval_status:status,quality_flag:'pass',coverage_status:'complete_required_files',model:'frozen'});
describe('daily demand chart contract',()=>{
 it('keeps calendar gaps and withholds ineligible observations and predictions',()=>{const points=calendarRows([row('2026-01-01',100,110),row('2026-01-03',120,130,'label_ineligible')],'2026-01-01','2026-01-03');expect(points).toHaveLength(3);expect(points[1]).toMatchObject({Actual:null,Forecast:null,status:'unavailable'});expect(points[2]).toMatchObject({Actual:null,Forecast:null,Error:null});expect(demandStats(points).n).toBe(1)});
 it('reconciles WAPE, MAE and signed error on exactly scored dates',()=>{const points=calendarRows([row('2026-01-01',100,110),row('2026-01-02',200,180)],'2026-01-01','2026-01-02');expect(points.map(p=>p.Error)).toEqual([10,-20]);expect(demandStats(points)).toMatchObject({n:2,mae:15,above:1,below:1});expect(demandStats(points).wape).toBeCloseTo(10)});
});
