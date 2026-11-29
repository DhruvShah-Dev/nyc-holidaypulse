import {test,expect} from '@playwright/test';
const views=['Executive Overview','Airport Intelligence','Subway Demand','Model Reliability','Holiday Planner'];
const shot=(name:string,project:string)=>`../screenshots/phase15b1/after/${name}-${project}.png`;

test('2026 simulation, provenance, filters and initial transfer',async({page},info)=>{
 const errors:string[]=[];page.on('pageerror',e=>errors.push(e.message));page.on('console',m=>{if(m.type()==='error')errors.push(m.text())});const navigationStart=Date.now();await page.goto('');await expect(page).toHaveTitle('NYC HolidayPulse');
 await expect(page.getByRole('heading',{name:'2026 Historical Simulation'})).toBeVisible();
 await expect(page.getByText('15.25%',{exact:true})).toBeVisible();
 await expect(page.getByText(/No validated 2026 prediction intervals/)).toBeVisible();
 await page.getByText('Source timing assumptions').click();
 await expect(page.getByText(/Currently captured source vintages and assumed historical availability/)).toBeVisible();
 await page.getByText('Source timing assumptions').click();
 const visibleMs=Date.now()-navigationStart;const initial=await page.evaluate(()=>({resources:performance.getEntriesByType('resource').filter(x=>x.name.includes('/data/')).map(x=>({name:x.name.split('/').pop(),transfer:(x as PerformanceResourceTiming).transferSize,decoded:(x as PerformanceResourceTiming).decodedBodySize})),measures:performance.getEntriesByType('measure').map(x=>({name:x.name,duration:x.duration})),memory:(performance as Performance & {memory?:{usedJSHeapSize:number}}).memory?.usedJSHeapSize||null}));
 expect(initial.resources.map(x=>x.name)).toEqual(['simulation_2026.json']);
 await page.screenshot({path:shot('2026-simulation',info.project.name),fullPage:true});
 await page.getByLabel('Information protocol').selectOption('publication_aware');await expect(page.getByText('18.82%',{exact:true})).toBeVisible();
 await page.getByLabel('Target family').selectOption('subway');await expect(page.getByText('9.07%',{exact:true})).toBeVisible();
 await page.getByLabel('Information protocol').selectOption('recent_data');await expect(page.getByText('8.68%',{exact:true})).toBeVisible();
 await expect(page.getByText(/All horizons · matched forecast keys/)).toBeVisible();
 await page.getByLabel('Horizon detail').selectOption('1');await expect(page.getByText(/Selected day 1:/)).toBeVisible();
 await page.getByRole('button',{name:'Reset'}).click();await expect(page.getByLabel('Horizon detail')).toHaveValue('7');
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

test('keyboard and context reset',async({page})=>{await page.goto('');await page.keyboard.press('Tab');await expect(page.getByRole('link',{name:'Skip to dashboard content'})).toBeFocused();await page.getByRole('button',{name:'Methodology'}).click();await expect(page.getByRole('dialog',{name:'Methodology'})).toBeVisible();await expect(page.getByRole('button',{name:'Close Methodology'})).toBeFocused();await expect(page.locator('.app')).toHaveAttribute('inert','');await page.keyboard.press('Escape');await expect(page.getByRole('dialog',{name:'Methodology'})).toHaveCount(0);await expect(page.getByRole('button',{name:'Methodology'})).toBeFocused();await page.getByLabel('Information protocol').selectOption('publication_aware');await page.getByRole('button',{name:'Prospective Forecasts'}).click();await page.getByRole('button',{name:'2026 Historical Simulation'}).click();await expect(page.getByLabel('Information protocol')).toHaveValue('recent_data');await page.getByRole('button',{name:'2025 Forecast Evaluation'}).click();await page.getByRole('button',{name:'About Airport taxi WAPE'}).focus();await expect(page.getByRole('tooltip')).toContainText('Sum of absolute forecast errors');await expect(page.locator('vite-error-overlay')).toHaveCount(0)});

test('production refresh and assets under project base',async({page,request})=>{
 const failed:string[]=[];page.on('requestfailed',r=>failed.push(r.url()));
 await page.goto('');await expect(page.getByText('15.25%',{exact:true})).toBeVisible();
 await page.reload();await expect(page.getByText('15.25%',{exact:true})).toBeVisible();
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
