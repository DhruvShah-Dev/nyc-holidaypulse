import {useEffect,useMemo,useState} from 'react';
import {CartesianGrid,Line,LineChart,ResponsiveContainer,Tooltip,XAxis,YAxis} from 'recharts';

type Row={series_id:string;horizon:number;target_date:string;point_forecast:number;target_unit:string;method:string;reference_service_date:string|null};
type Snapshot={schema_version:number;status:'ISSUED'|'NO_ISSUE';issuance_id?:string;issued_at_utc?:string;issued_at_ny?:string;convention?:string;model_id?:string;interval_status?:string;freshness?:Record<string,{latest_complete_observation_date:string;history_age_days:number}>;rows:Row[]};
const labels:Record<string,string>={jfk_pickup:'JFK pickups',jfk_dropoff:'JFK drop-offs',lga_pickup:'LaGuardia pickups',lga_dropoff:'LaGuardia drop-offs',mta_225:'Rockefeller Center',mta_607:'Herald Square',mta_610:'Grand Central',mta_611:'Times Square'};
const series=Object.keys(labels);
const number=(v:number)=>new Intl.NumberFormat('en-US',{maximumFractionDigits:0}).format(v);
const dateLabel=(v:string)=>new Date(`${v}T12:00:00Z`).toLocaleDateString('en-US',{timeZone:'America/New_York',weekday:'short',month:'short',day:'numeric'});
export function newYorkToday(now=new Date()){
 const parts=new Intl.DateTimeFormat('en-US',{timeZone:'America/New_York',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(now);
 const get=(type:string)=>parts.find(p=>p.type===type)?.value||'';
 return `${get('year')}-${get('month')}-${get('day')}`;
}
export function validateSnapshot(raw:unknown):Snapshot{
 const s=raw as Snapshot;
 if(!s||s.schema_version!==1||!Array.isArray(s.rows))throw Error('Invalid prospective data');
 if(s.status==='NO_ISSUE'&&s.rows.length===0)return s;
 if(s.status!=='ISSUED'||!s.issuance_id||!s.issued_at_utc||s.convention!=='prospective_next_full_day_v1'||s.interval_status!=='unavailable'||s.rows.length!==56)throw Error('Unverified prospective grid');
 const issuedDay=newYorkToday(new Date(s.issued_at_utc));
 const keySet=new Set<string>();
 for(const r of s.rows){
  const key=`${r.series_id}:${r.horizon}`;
  const unit=r.series_id.startsWith('mta_')?'estimated_subway_entries':'recorded_yellow_taxi_trips';
  const expected=new Date(`${issuedDay}T12:00:00Z`);expected.setUTCDate(expected.getUTCDate()+r.horizon);
  if(!series.includes(r.series_id)||!Number.isInteger(r.horizon)||r.horizon<1||r.horizon>7||keySet.has(key)||r.target_unit!==unit||r.target_date!==expected.toISOString().slice(0,10)||!Number.isFinite(r.point_forecast)||r.point_forecast<0)throw Error('Invalid prospective row');
  keySet.add(key);
 }
 return s;
}
export default function Prospective(){
 const [snapshot,setSnapshot]=useState<Snapshot|null>(null),[error,setError]=useState(''),[selected,setSelected]=useState(series[0]);
 useEffect(()=>{const abort=new AbortController();fetch(`${import.meta.env.BASE_URL}data/prospective_latest.json`,{signal:abort.signal,cache:'no-store'}).then(r=>{if(!r.ok)throw Error(`HTTP ${r.status}`);return r.json()}).then(v=>setSnapshot(validateSnapshot(v))).catch(e=>{if(e.name!=='AbortError')setError(String(e))});return()=>abort.abort()},[]);
 const today=newYorkToday();
 const future=useMemo(()=>snapshot?.rows.filter(r=>r.series_id===selected&&r.target_date>today).sort((a,b)=>a.horizon-b.horizon)||[],[snapshot,selected,today]);
 if(error)return <section className="prospective-empty" role="alert"><h3>Forecast unavailable</h3><p>The published forecast could not be verified: {error}.</p></section>;
 if(!snapshot)return <div className="loading" role="status">Loading issued forecast…</div>;
 if(snapshot.status==='NO_ISSUE')return <section className="prospective-empty" role="status"><h3>No genuinely issued forecasts yet</h3><p>Future forecasts appear here after a verified issue. Historical rehearsals are excluded.</p></section>;
 const issueDate=newYorkToday(new Date(snapshot.issued_at_utc!));
 const daysBehind=Math.round((Date.parse(`${today}T12:00:00Z`)-Date.parse(`${issueDate}T12:00:00Z`))/86400000);
 const localHour=Number(new Intl.DateTimeFormat('en-US',{timeZone:'America/New_York',hour:'2-digit',hourCycle:'h23'}).format(new Date()));
 const stale=daysBehind>1||(daysBehind===1&&localHour>=10);
 const pending=daysBehind===1&&!stale;
 const unit=selected.startsWith('mta_')?'estimated station entries':'recorded yellow-taxi trips';
 const fresh=snapshot.freshness?.[selected];
 return <div className="prospective-view">
  <div className={'prospective-status'+(stale?' stale':'')} role="status"><strong>{stale?'Last verified issue · update overdue':pending?"Last verified issue · today's update pending":'Verified issued forecast'}</strong><span>Issued {new Date(snapshot.issued_at_utc!).toLocaleString('en-US',{timeZone:'America/New_York',dateStyle:'medium',timeStyle:'short'})} New York time · ID {snapshot.issuance_id}</span></div>
  <div className="prospective-controls"><label className="field"><span>Airport flow or station</span><select value={selected} onChange={e=>setSelected(e.target.value)}>{series.map(s=><option key={s} value={s}>{labels[s]}</option>)}</select></label><p>Point forecasts only. Validated prediction intervals are unavailable.</p></div>
  {future.length?<><section className="panel"><div className="panel-head"><h3>Next available forecast dates · {labels[selected]}</h3><span>{unit}</span></div><div className="chart" role="img" aria-label={`Seven-day point forecast for ${labels[selected]}`}><ResponsiveContainer width="100%" height="100%"><LineChart data={future}><CartesianGrid vertical={false} stroke="#dce5e4"/><XAxis dataKey="target_date" tickFormatter={dateLabel}/><YAxis width={68} tickFormatter={number} domain={[0,'auto']}/><Tooltip labelFormatter={v=>dateLabel(String(v))} formatter={v=>[number(Number(v)),unit]}/><Line dataKey="point_forecast" name="Predicted" stroke="#198f8a" strokeWidth={3} dot={{r:4}} isAnimationActive={false}/></LineChart></ResponsiveContainer></div></section><section className="panel"><div className="panel-head"><h3>Daily forecast values</h3><span>Future dates only</span></div><div className="table-scroll" role="region" aria-label="Prospective forecast table" tabIndex={0}><table><thead><tr><th scope="col">Target date</th><th scope="col">Day</th><th scope="col">Predicted demand</th><th scope="col">Last reference date</th></tr></thead><tbody>{future.map(r=><tr key={r.target_date}><td>{dateLabel(r.target_date)}</td><td>{r.horizon}</td><td>{number(r.point_forecast)} {unit}</td><td>{r.reference_service_date||'Fitted weekday median'}</td></tr>)}</tbody></table></div></section></>:<section className="prospective-empty" role="status"><h3>Forecast expired</h3><p>No future target dates remain in the last verified issue. A new forecast has not passed issuance checks.</p></section>}
  <p className="prospective-foot">Latest complete {selected.startsWith('mta_')?'station':'taxi'} observation: {fresh?.latest_complete_observation_date||'unavailable'} · {fresh?.history_age_days??'—'} days old at issue. Model {snapshot.model_id}. Historical accuracy elsewhere in this dashboard is retrospective.</p>
 </div>;
}
