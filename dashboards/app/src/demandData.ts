export type Daily={protocol:string;series_id:string;target_date:string;forecast_origin:string;horizon:number;actual:number|null;prediction:number|null;label_eligible:boolean;eval_status:string;quality_flag:string;coverage_status:string|null;model:string};
export type HolidayPoint={holiday:string;year:number;series_id:string;date:string;relative_day:number;actual:number|null;reference_median:number|null;reference_n:number;index:number|null;complete_window:boolean};
type Packed={version:string;lineage:Record<string,string>;columns:string[];rows:unknown[][]};
export function unpack<T>(asset:Packed):T[]{return asset.rows.map(values=>Object.fromEntries(asset.columns.map((column,i)=>[column,values[i]])) as T)}
export function calendarRows(rows:Daily[],start:string,end:string){
 const byDate=new Map(rows.map(r=>[r.target_date,r]));const points:{date:string;Actual:number|null;Forecast:number|null;Error:number|null;AbsoluteError:number|null;status:string}[]=[];
 for(let time=Date.parse(start+'T00:00:00Z');time<=Date.parse(end+'T00:00:00Z');time+=86400000){const date=new Date(time).toISOString().slice(0,10),r=byDate.get(date),actual=r?.label_eligible&&r.actual!==null?r.actual:null,scored=r?.eval_status==='scored'&&actual!==null&&r.prediction!==null;points.push({date,Actual:actual??null,Forecast:scored?r!.prediction:null,Error:scored?r!.prediction!-actual!:null,AbsoluteError:scored?Math.abs(r!.prediction!-actual!):null,status:r?.eval_status||'unavailable'})}
 return points;
}
export function demandStats(rows:ReturnType<typeof calendarRows>){const scored=rows.filter(r=>r.Error!==null&&r.Actual!==null);const abs=scored.reduce((n,r)=>n+r.AbsoluteError!,0),actual=scored.reduce((n,r)=>n+r.Actual!,0);return {n:scored.length,wape:actual>0?100*abs/actual:null,mae:scored.length?abs/scored.length:null,above:scored.filter(r=>r.Error!>0).length,below:scored.filter(r=>r.Error!<0).length}}
export const seriesNames:Record<string,string>={jfk_pickup:'JFK pickups',jfk_dropoff:'JFK drop-offs',lga_pickup:'LaGuardia pickups',lga_dropoff:'LaGuardia drop-offs',mta_225:'Rockefeller Center',mta_607:'Herald Square',mta_610:'Grand Central',mta_611:'Times Square'};
export const seriesFor=(family:string)=>family==='airport'?['jfk_pickup','jfk_dropoff','lga_pickup','lga_dropoff']:['mta_225','mta_607','mta_610','mta_611'];
