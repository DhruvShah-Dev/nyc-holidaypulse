export type Forecast={protocol:string;series_id:string;forecast_origin:string;horizon:number;target_date:string;target_split:string;source_category:string;target_unit:string;actual:number|null;prediction:number|null;selected_model:string;point_issue_feasible:boolean;coverage_status:string|null;forecast_error:number|null;absolute_error:number|null;interval_availability_status:string;lower_80:number|null;upper_80:number|null;lower_90:number|null;upper_90:number|null;interval_hit_80:boolean|null;interval_hit_90:boolean|null;interval_width_90:number|null;calibration_method:string|null;reference_median:number|null;reference_p75:number|null;reference_rows:number|null;reference_rule:string|null;forecast_historical_percentile:number|null;forecast_demand_index:number|null;demand_tier:string|null;review_flag:boolean;review_status:string;actual_above_reference_p75:boolean|null};
export type Holiday={protocol:string;series_id:string;forecast_origin:string;horizon:number;target_date:string;holiday:string;season_year:number;relative_day:number;holiday_date:string|null;complete_window:boolean;evaluated_test_window_complete:boolean};
export type Series={series_id:string;source:string;area:string;direction_feature:string|null;target_unit:string};
export type Historical={series_id:string;target_date:string;actual_demand:number|null;coverage_status:string};
export const key=(r:Pick<Forecast,'protocol'|'series_id'|'forecast_origin'|'horizon'|'target_date'>)=>[r.protocol,r.series_id,r.forecast_origin,r.horizon,r.target_date].join('|');
export function stats(rows:Forecast[]){const valid=rows.filter(r=>r.actual!==null&&r.prediction!==null&&(r.coverage_status==='complete'||(r.source_category==='subway_station'&&r.coverage_status===null)));const intervals=valid.filter(r=>r.lower_90!==null&&r.upper_90!==null);const denominator=valid.reduce((n,r)=>n+r.actual!,0);const reviews=intervals.filter(r=>r.review_status!=='unavailable');const tp=reviews.filter(r=>r.review_flag&&r.actual_above_reference_p75).length;const fp=reviews.filter(r=>r.review_flag&&!r.actual_above_reference_p75).length;const fn=reviews.filter(r=>!r.review_flag&&r.actual_above_reference_p75).length;return {n:valid.length,wape:denominator?valid.reduce((n,r)=>n+Math.abs(r.actual!-r.prediction!),0)/denominator:null,mae:valid.length?valid.reduce((n,r)=>n+Math.abs(r.actual!-r.prediction!),0)/valid.length:null,rmse:valid.length?Math.sqrt(valid.reduce((n,r)=>n+(r.actual!-r.prediction!)**2,0)/valid.length):null,bias:valid.length?valid.reduce((n,r)=>n+(r.prediction!-r.actual!),0)/valid.length:null,forecastCoverage:rows.length?valid.length/rows.length:null,intervalN:intervals.length,intervalCoverage:intervals.length?intervals.filter(r=>r.actual!>=r.lower_90!&&r.actual!<=r.upper_90!).length/intervals.length:null,width:intervals.length?intervals.reduce((n,r)=>n+r.upper_90!-r.lower_90!,0)/intervals.length:null,reviewFrequency:reviews.length?reviews.filter(r=>r.review_flag).length/reviews.length:null,precision:tp+fp?tp/(tp+fp):null,recall:tp+fn?tp/(tp+fn):null,missingIntervals:valid.length-intervals.length};}
export const pct=(n:number|null,d=1)=>n===null?'—':`${(n*100).toFixed(d)}%`;
export const num=(n:number|null,d=0)=>n===null?'—':new Intl.NumberFormat('en-US',{maximumFractionDigits:d}).format(n);
export const family=(r:Forecast)=>r.source_category==='airport_yellow_taxi'?'airport':'subway';
export function historicalCoverage(rows:Historical[],ids:string[]){
 const wanted=new Set(ids),byDate=new Map<string,Map<string,number>>();
 for(const r of rows){if(!wanted.has(r.series_id))continue;const date=byDate.get(r.target_date)||new Map<string,number>();
  if(['complete','complete_daily_aggregate'].includes(r.coverage_status)&&r.actual_demand!==null&&Number.isFinite(r.actual_demand))date.set(r.series_id,r.actual_demand);byDate.set(r.target_date,date)}
 const dates=[...byDate.keys()].sort();if(!dates.length)return {points:[],availableDates:0,excludedDates:0,selectedSeries:wanted.size};
 const points:{date:string;Observed:number|null}[]=[];let excludedDates=0;
 for(let time=Date.parse(dates[0]+'T00:00:00Z');time<=Date.parse(dates[dates.length-1]+'T00:00:00Z');time+=86400000){
  const date=new Date(time).toISOString().slice(0,10),values=byDate.get(date),valid=values?.size===wanted.size&&wanted.size>0;
  points.push({date,Observed:valid?[...values!.values()].reduce((a,b)=>a+b,0)/values!.size:null});
  if(values&&!valid)excludedDates++;
 }
 return {points,availableDates:points.filter(r=>r.Observed!==null).length,excludedDates,selectedSeries:wanted.size};
}
export function forecastChart(rows:Forecast[]){
 const ids=new Set(rows.map(r=>r.series_id));const dates=new Map<string,Forecast[]>();
 for(const r of rows){const group=dates.get(r.target_date)||[];group.push(r);dates.set(r.target_date,group)}
 const sorted=[...dates.keys()].sort();if(!sorted.length)return {points:[],selectedSeries:ids.size,availableIntervals:0,excludedDates:0};
 const points=[];let excludedDates=0;
 for(let time=Date.parse(sorted[0]+'T00:00:00Z');time<=Date.parse(sorted[sorted.length-1]+'T00:00:00Z');time+=86400000){const date=new Date(time).toISOString().slice(0,10),group=dates.get(date)||[];
  const valid=group.length===ids.size&&ids.size>0&&group.every(r=>r.actual!==null&&r.prediction!==null);if(group.length>0&&!valid)excludedDates++;
  const one=valid&&ids.size===1?group[0]:null;
  points.push({date,Actual:valid?group.reduce((n,r)=>n+r.actual!,0)/group.length:null,Forecast:valid?group.reduce((n,r)=>n+r.prediction!,0)/group.length:null,
   Lower80:one?.lower_80??null,Upper80:one?.upper_80??null,Lower90:one?.lower_90??null,Upper90:one?.upper_90??null});}
 return {points,selectedSeries:ids.size,availableIntervals:points.filter(r=>r.Lower90!==null&&r.Upper90!==null).length,excludedDates};
}
