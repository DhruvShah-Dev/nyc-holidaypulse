import {chromium} from '@playwright/test';

const base = process.env.HOLIDAYPULSE_PREVIEW_URL || 'http://127.0.0.1:4180/nyc-holidaypulse/';
const browser = await chromium.launch();
for (const width of [1440, 390]) {
  const page = await browser.newPage({viewport: {width, height: width === 390 ? 844 : 900}});
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  const started = Date.now();
  const response = await page.goto(base);
  await page.getByText('50,848 forecast rows').waitFor();
  const renderMs = Date.now() - started;
  await page.getByRole('navigation').count();
  const resources = await page.evaluate(() => performance.getEntriesByType('resource').filter(x => x.name.includes('/data/')).map(x => ({name: x.name.split('/').pop(), duration_ms: Math.round(x.duration), transfer_bytes: x.transferSize, decoded_bytes: x.decodedBodySize})));
  const parse = await page.evaluate(() => performance.getEntriesByType('measure').filter(x => x.name.startsWith('parse:') || x.name.startsWith('unpack:')).map(x => ({name: x.name, duration_ms: Math.round(x.duration)})));
  const interactionStart = Date.now();
  await page.getByLabel('Horizon').selectOption('1');
  await page.getByText('horizon 1 targets issue date +0 days').waitFor();
  const horizonInteractionMs = Date.now() - interactionStart;
  if (response.status() !== 200 || errors.length) throw new Error(JSON.stringify({status: response.status(), errors}));
  console.log(JSON.stringify({width, status: response.status(), render_ms: renderMs, horizon_interaction_ms: horizonInteractionMs, resources, parse}));
  await page.close();
}
await browser.close();
