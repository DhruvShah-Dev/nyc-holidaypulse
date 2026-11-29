export type MetricRow={protocol:string;family:string;series_id?:string;horizon?:number;month?:string;n:number;absolute_error_sum:number;actual_sum:number;squared_error_sum?:number;signed_error_sum?:number};
export type Coverage={protocol:string;family:string;total:number;scored:number;ineligible:number;preflight_rejected:number};
export type Benchmark={protocol:string;source_category:string;series_id:string;selected_model:string;benchmark_model:string;matched_n:number;selected_wape_pct:number;benchmark_wape_pct:number};
export type Bundle={lineage:{policy_sha256:string;predictions_sha256:string;matched_rows_sha256:string;export_version:string};periods:Record<string,string[]>;primary:MetricRow[];series:MetricRow[];horizons:MetricRow[];monthly:MetricRow[];coverage:Coverage[];benchmarks:Benchmark[];comparison_2025:MetricRow[]};
const record=(v:unknown):v is Record<string,unknown>=>typeof v==='object'&&v!==null&&!Array.isArray(v);
export function parseBundle(value:unknown):Bundle{
 if(!record(value)||!record(value.lineage)||value.lineage.export_version!=='phase15a1-v1'||!record(value.periods)||!['policy_sha256','predictions_sha256','matched_rows_sha256'].every(k=>typeof (value.lineage as Record<string,unknown>)[k]==='string'))throw Error('Unsupported or incomplete 2026 reporting schema');
 for(const key of ['primary','series','horizons','monthly','coverage','benchmarks','comparison_2025'])if(!Array.isArray(value[key]))throw Error(`Missing 2026 reporting group: ${key}`);
 for(const key of ['primary','series','horizons','monthly','comparison_2025'])for(const row of value[key] as unknown[]){if(!record(row)||typeof row.protocol!=='string'||typeof row.family!=='string'||!['n','absolute_error_sum','actual_sum'].every(k=>typeof row[k]==='number'&&Number.isFinite(row[k])))throw Error(`Invalid 2026 ${key} row`)}
 for(const row of value.coverage as unknown[])if(!record(row)||typeof row.protocol!=='string'||typeof row.family!=='string'||!['total','scored','ineligible','preflight_rejected'].every(k=>finite(row[k])&&row[k]>=0))throw Error('Invalid 2026 coverage row');
 for(const row of value.benchmarks as unknown[])if(!record(row)||!['protocol','source_category','series_id','selected_model','benchmark_model'].every(k=>typeof row[k]==='string')||!['matched_n','selected_wape_pct','benchmark_wape_pct'].every(k=>finite(row[k])))throw Error('Invalid 2026 benchmark row');
 return value as Bundle;
}
export const finite=(v:unknown):v is number=>typeof v==='number'&&Number.isFinite(v);
export function wape(row:MetricRow|undefined):number|null{return row&&finite(row.actual_sum)&&row.actual_sum>0&&finite(row.absolute_error_sum)&&row.absolute_error_sum>=0&&finite(row.n)&&row.n>0?100*row.absolute_error_sum/row.actual_sum:null}
export function mean(sum:unknown,n:unknown):number|null{return finite(sum)&&finite(n)&&n>0?sum/n:null}
export function rmse(row:MetricRow|undefined):number|null{const average=row&&finite(row.squared_error_sum)&&row.squared_error_sum>=0?mean(row.squared_error_sum,row.n):null;return average===null?null:Math.sqrt(average)}
