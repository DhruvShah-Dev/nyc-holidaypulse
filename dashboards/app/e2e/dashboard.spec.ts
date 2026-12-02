import {test,expect} from '@playwright/test';
const views=['Executive Overview','Airport Intelligence','Subway Demand','Model Reliability','Holiday Planner'];
const shot=(name:string,project:string)=>`../screenshots/phase16/after/${name}-${project}.png`;
const prospectiveSeries=['jfk_pickup','jfk_dropoff','lga_pickup','lga_dropoff','mta_225','mta_607','mta_610','mta_611'];
const prospectiveFixture={schema_version:1,status:'ISSUED',issuance_id:'issue-browser-test',issued_at_utc:'2026-12-02T14:05:00Z',issued_at_ny:'2026-12-02T09:05:00-05:00',convention:'prospective_next_full_day_v1',model_id:'model:browser-test',interval_status:'unavailable',freshness:Object.fromEntries(prospectiveSeries.map(s=>[s,{latest_complete_observation_date:'2026-11-20',history_age_days:12}])),rows:prospectiveSeries.flatMap(series_id=>Array.from({length:7},(_,i)=>({series_id,horizon:i+1,target_date:`2026-12-${String(i+3).padStart(2,'0')}`,point_forecast:100+i,target_unit:series_id.startsWith('mta_')?'estimated_subway_entries':'recorded_yellow_taxi_trips',method:'B1',reference_service_date:'2026-11-20'})))};

test('verified prospective points and stale dates render on each viewport',async({page},info)=>{
 await page.clock.install({time:new Date('2026-12-02T15:00:00Z')});
 await page.route('**/data/prospective_latest.json',route=>route.fulfill({json:prospectiveFixture}));
 await page.goto('');await page.getByRole('button',{name:'Prospective Forecasts'}).click();
 await expect(page.getByText('Verified issued forecast')).toBeVisible();
 await expect(page.getByRole('region',{name:'Prospective forecast table'}).locator('tbody tr')).toHaveCount(7);
 await page.getByLabel('Airport flow or station').selectOption('mta_225');
 await expect(page.getByRole('img',{name:/Rockefeller Center/})).toBeVisible();
 await expect(page.getByText(/Validated prediction intervals are unavailable/)).toBeVisible();
 await page.screenshot({path:info.outputPath('prospective-issued.png'),fullPage:true});
 await page.clock.setFixedTime(new Date('2026-12-03T13:00:00Z'));
 await page.getByLabel('Airport flow or station').selectOption('jfk_pickup');
 await expect(page.getByText("Last verified issue · today's update pending")).toBeVisible();
 await page.clock.setFixedTime(new Date('2026-12-04T15:00:00Z'));
 await page.getByLabel('Airport flow or station').selectOption('mta_607');
 await expect(page.getByText('Last verified issue · update overdue')).toBeVisible();
 await expect(page.getByRole('region',{name:'Prospective forecast table'}).locator('tbody tr')).toHaveCount(5);
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
});

test('2026 simulation, provenance, filters and initial transfer',async({page},info)=>{
 const errors:string[]=[];page.on('pageerror',e=>errors.push(e.message));page.on('console',m=>{if(m.type()==='error')errors.push(m.text())});const navigationStart=Date.now();await page.goto('');await expect(page).toHaveTitle('NYC HolidayPulse');
 await expect(page.getByRole('heading',{name:'2026 Historical Simulation'})).toBeVisible();
 await expect(page.getByText('15.25%',{exact:true})).toBeVisible();
 await expect(page.getByText(/No validated 2026 prediction intervals/)).toBeVisible();
 await page.getByText('Source timing assumptions').click();
 await expect(page.getByText(/Currently captured source vintages and assumed historical availability/)).toBeVisible();
 await page.getByText('Source timing assumptions').click();
 const visibleMs=Date.now()-navigationStart;const initial=await page.evaluate(()=>({resources:performance.getEntriesByType('resource').filter(x=>x.name.includes('/data/')).map(x=>({name:x.name.split('/').pop(),transfer:(x as PerformanceResourceTiming).transferSize,decoded:(x as PerformanceResourceTiming).decodedBodySize})),measures:performance.getEntriesByType('measure').map(x=>({name:x.name,duration:x.duration})),memory:(performance as Performance & {memory?:{usedJSHeapSize:number}}).memory?.usedJSHeapSize||null}));
 expect(initial.resources.map(x=>x.name)).toContain('simulation_2026.json');
 await page.screenshot({path:shot('2026-simulation',info.project.name),fullPage:true});
 await page.getByLabel('Information protocol').selectOption('publication_aware');await expect(page.getByText('18.82%',{exact:true})).toBeVisible();
 await page.getByLabel('Target family').selectOption('subway');await expect(page.getByText('9.07%',{exact:true})).toBeVisible();
 await page.getByLabel('Information protocol').selectOption('recent_data');await expect(page.getByText('8.68%',{exact:true})).toBeVisible();
 await expect(page.getByText(/All horizons · matched forecast keys/)).toBeVisible();
 await page.getByLabel('Inspect forecast day').selectOption('1');await expect(page.getByText(/Inspected day 1:/)).toBeVisible();
 await page.getByRole('button',{name:'Reset'}).click();await expect(page.getByLabel('Inspect forecast day')).toHaveValue('7');
 expect(errors).toEqual([]);expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
 console.log(JSON.stringify({project:info.project.name,visible_ms:visibleMs,initial}));
});

test('2025 views, historical coverage and prospective empty state',async({page},info)=>{
 const errors:string[]=[];page.on('pageerror',e=>errors.push(e.message));page.on('console',m=>{if(m.type()==='error')errors.push(m.text())});
 await page.goto('');await page.getByRole('button',{name:'2025 Forecast Evaluation'}).click();await expect(page.getByText('50,848 forecast rows')).toBeVisible();
 for(const name of views){if(info.project.name==='mobile')await page.getByRole('button',{name:'Toggle menu'}).click();await page.getByRole('navigation').getByRole('button',{name:new RegExp(name)}).click();await expect(page.getByRole('heading',{name,exact:true})).toBeVisible();await page.screenshot({path:shot(name.toLowerCase().replaceAll(' ','-'),info.project.name),fullPage:true})}
 await page.getByRole('combobox',{name:'Horizon'}).selectOption('1');await expect(page.locator('.scope-line')).toContainText('day 1 (issue +0)');
 await page.getByRole('button',{name:'More filters'}).click();await page.getByLabel('From target date').fill('2025-11-20');await expect(page.getByLabel('Through target date')).toHaveAttribute('min','2025-11-20');
 await page.getByRole('button',{name:'Reset'}).click();await expect(page.getByRole('combobox',{name:'Horizon'})).toHaveValue('7');
 await page.getByRole('button',{name:'Historical Demand'}).click();await expect(page.getByRole('heading',{name:'Choose a demand source'})).toBeVisible();
 await page.getByRole('button',{name:/Recorded airport taxi trips/}).click();await expect(page.getByText(/unmatched dates excluded/)).toBeVisible();
 await page.getByRole('combobox',{name:/^Airport/}).selectOption('jfk');await page.getByRole('combobox',{name:/^Direction/}).selectOption('pickup');await expect(page.getByText(/0 unmatched dates excluded/)).toBeVisible();
 await page.screenshot({path:shot('historical-demand',info.project.name),fullPage:true});
 await page.getByRole('button',{name:'Prospective Forecasts'}).click();await expect(page.getByRole('heading',{name:'No genuinely issued forecasts yet'})).toBeVisible();await page.screenshot({path:shot('prospective-empty',info.project.name),fullPage:true});
 await page.getByRole('button',{name:'2026 Historical Simulation'}).click();await expect(page.getByText('15.25%',{exact:true})).toBeVisible();
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);expect(errors).toEqual([]);
});

test('keyboard and context reset',async({page})=>{await page.goto('');await page.keyboard.press('Tab');await expect(page.getByRole('link',{name:'Skip to dashboard content'})).toBeFocused();await page.getByRole('button',{name:'Methodology'}).click();await expect(page.getByRole('dialog',{name:'Methodology'})).toBeVisible();await expect(page.getByRole('button',{name:'Close Methodology'})).toBeFocused();await expect(page.locator('.app')).toHaveAttribute('inert','');await page.keyboard.press('Escape');await expect(page.getByRole('dialog',{name:'Methodology'})).toHaveCount(0);await expect(page.getByRole('button',{name:'Methodology'})).toBeFocused();await page.getByLabel('Information protocol').selectOption('recent_data');await page.getByRole('button',{name:'Prospective Forecasts'}).click();await page.getByRole('button',{name:'2026 Historical Simulation'}).click();await page.getByRole('button',{name:'2025 Forecast Evaluation'}).click();await expect(page.getByLabel('Information protocol')).toHaveValue('publication_aware');await page.getByRole('button',{name:'About Airport taxi WAPE'}).focus();await expect(page.getByRole('tooltip')).toContainText('sum of absolute forecast errors');await expect(page.locator('vite-error-overlay')).toHaveCount(0)});

test('production refresh and assets under project base',async({page,request})=>{
 const failed:string[]=[];page.on('requestfailed',r=>failed.push(r.url()));
 await page.goto('');await expect(page.getByText('15.25%',{exact:true})).toBeVisible();
 await expect(page.getByText('31 scored dates')).toBeVisible();await page.reload();await expect(page.getByText('15.25%',{exact:true})).toBeVisible();await expect(page.getByText('31 scored dates')).toBeVisible();
 const assets=await page.locator('script[src],link[rel="stylesheet"]').evaluateAll(nodes=>nodes.map(n=>(n as HTMLScriptElement|HTMLLinkElement).getAttribute('src')||(n as HTMLLinkElement).getAttribute('href')));
 expect(assets.every(path=>path?.startsWith('/nyc-holidaypulse/'))).toBe(true);
 expect((await request.get('data/simulation_2026.json')).ok()).toBe(true);
 expect(failed).toEqual([]);
});

test('missing simulation group stays readable',async({page})=>{
 await page.route('**/data/simulation_2026.json',async route=>{const response=await route.fetch();const data=await response.json();data.primary=data.primary.filter((r:{protocol:string;family:string})=>!(r.protocol==='recent_data'&&r.family==='airport'));await route.fulfill({response,json:data})});
 await page.goto('');await expect(page.getByText(/Some reporting groups are unavailable/)).toBeVisible();
 await expect(page.getByText('—',{exact:true}).first()).toBeVisible();
 await expect(page.getByRole('heading',{name:/Selected vs matched baseline/})).toBeVisible();
 await expect(page.locator('body')).not.toContainText('NaN');await expect(page.locator('body')).not.toContainText('Infinity');
});

test('demand, holiday and error charts stay synchronized',async({page},info)=>{
 const errors:string[]=[];page.on('pageerror',e=>errors.push(e.message));await page.goto('');
 await expect(page.getByText('31 scored dates')).toBeVisible();
 await expect(page.getByRole('img',{name:/Observed and predicted daily recorded yellow-taxi trips for JFK pickups/})).toBeVisible();
 await page.screenshot({path:shot('airport-demand',info.project.name),fullPage:true});
 await page.getByLabel('Airport or station').selectOption('lga_dropoff');
 await expect(page.getByRole('img',{name:/LaGuardia drop-offs/}).first()).toBeVisible();
 await page.getByLabel('Observed holiday',{exact:true}).selectOption('christmas');await page.getByLabel('Observed year').selectOption('2024');await page.getByLabel('Holiday measure').selectOption('Index');
 await expect(page.getByRole('img',{name:/Observed demand index by days from christmas in 2024/})).toBeVisible();
 await page.screenshot({path:shot('holiday-explorer',info.project.name),fullPage:true});
 await page.getByLabel('Target family').selectOption('subway');await expect(page.getByLabel('Airport or station')).toHaveValue('mta_225');
 await page.getByLabel('Target month').selectOption('2026-11');await expect(page.getByRole('img',{name:/^Observed and predicted daily estimated station entries for Rockefeller Center/})).toBeVisible();
 await page.getByLabel('Inspect forecast day').selectOption('1');await expect(page.getByText(/Inspected day 1:/)).toBeVisible();
 await page.screenshot({path:shot('subway-demand',info.project.name),fullPage:true});
 await page.getByRole('button',{name:'Reset'}).click();await expect(page.getByLabel('Airport or station')).toHaveValue('jfk_pickup');
 await expect(page.locator('body')).not.toContainText('NaN');await expect(page.locator('body')).not.toContainText('Infinity');
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);expect(errors).toEqual([]);
});
