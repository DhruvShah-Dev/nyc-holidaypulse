import {test,expect} from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

test('automated accessibility audit of primary contexts',async({page})=>{
 await page.goto('');
 await expect(page.getByText('15.25%',{exact:true})).toBeVisible();
 const contexts=['2026 Historical Simulation','2025 Forecast Evaluation','Historical Demand','Prospective Forecasts'];
 for(const context of contexts){
  if(context!=='2026 Historical Simulation')await page.getByRole('button',{name:context,exact:true}).click();
  if(context==='2025 Forecast Evaluation')await expect(page.getByText('50,848 forecast rows')).toBeVisible();
  if(context==='Historical Demand')await expect(page.getByRole('heading',{name:'Explore observed demand by source'})).toBeVisible();
  const result=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa']).analyze();
  expect(result.violations.map(v=>({id:v.id,impact:v.impact,targets:v.nodes.map(n=>n.target)})),context).toEqual([]);
 }
});
