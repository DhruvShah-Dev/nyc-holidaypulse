import {test,expect} from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

test('automated accessibility audit of primary contexts',async({page})=>{
 await page.goto('');
 await expect(page.getByText('15.25%',{exact:true})).toBeVisible();
 const contexts=['2026 Historical Simulation','2025 Forecast Evaluation','Historical Demand','Prospective Forecasts'];
 for(const context of contexts){
  if(context!=='2026 Historical Simulation')await page.getByRole('button',{name:context,exact:true}).click();
  if(context==='2025 Forecast Evaluation')await expect(page.getByText('50,848 forecast rows')).toBeVisible();
  if(context==='Historical Demand')await expect(page.getByRole('heading',{name:'Choose a demand source'})).toBeVisible();
  const result=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa']).analyze();
  expect(result.violations.map(v=>({id:v.id,impact:v.impact,targets:v.nodes.map(n=>n.target)})),context).toEqual([]);
 }
 await page.getByRole('button',{name:'2025 Forecast Evaluation',exact:true}).click();
 for(const view of ['Airport Intelligence','Subway Demand','Model Reliability','Holiday Planner']){
  if(page.viewportSize()?.width===390)await page.getByRole('button',{name:'Toggle menu'}).click();
  await page.getByRole('navigation').getByRole('button',{name:view}).click();
  await expect(page.getByRole('heading',{name:view,exact:true})).toBeVisible();
  const result=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa']).analyze();
  expect(result.violations.map(v=>({id:v.id,impact:v.impact,targets:v.nodes.map(n=>n.target)})),view).toEqual([]);
 }
 await page.getByRole('button',{name:'Methodology'}).click();
 const drawer=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa']).analyze();
 expect(drawer.violations.map(v=>({id:v.id,impact:v.impact,targets:v.nodes.map(n=>n.target)})),'Methodology drawer').toEqual([]);
});
