// Phone-width regression check: every route must fit the viewport at 320 and 390.
// Run the app (backend + vite), then: node scripts/mobile-fit.mjs
import { chromium } from 'playwright';
const API = 'http://localhost:8000/api/v1';
const APP = 'http://localhost:5173';
const S = '/downloads/bsocial-shots';
const PW = 'Str0ngPassw0rd!';
const rnd = Math.random().toString(36).slice(2, 6);
const me = { email: `fit${rnd}@example.com`, username: `fit${rnd}`, display_name: 'Nour Hassan', password: PW };
const h = (t) => ({ authorization: `Bearer ${t}`, 'content-type': 'application/json' });
const reg = await (await fetch(`${API}/auth/register`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(me) })).json();
const token = reg.access_token;
// a page and a group so those routes have content
const page = await (await fetch(`${API}/pages`, { method: 'POST', headers: h(token), body: JSON.stringify({ name: 'Nile Roasters' }) })).json();
await fetch(`${API}/groups`, { method: 'POST', headers: h(token), body: JSON.stringify({ name: 'Corniche Runners', privacy: 'public' }) });
await fetch(`${API}/posts`, { method: 'POST', headers: h(token), body: JSON.stringify({ body: 'A post long enough to wrap on a narrow phone screen without pushing the layout sideways.', visibility: 'public' }) });

const browser = await chromium.launch();
const routes = ['/home', '/discover', '/messages', '/groups', '/pages', `/pages/${page.slug}`, `/u/${me.username}`, '/search?q=post', '/friends'];
for (const width of [320, 390]) {
  const pageCtx = await browser.newPage({ viewport: { width, height: 780 }, deviceScaleFactor: 2 });
  await pageCtx.goto(`${APP}/login`, { waitUntil: 'domcontentloaded' });
  await pageCtx.waitForSelector('input[type="email"]', { timeout: 60000 });
  await pageCtx.locator('input[type="email"]').fill(me.email);
  await pageCtx.locator('input[type="password"]').fill(PW);
  await pageCtx.locator('button[type="submit"]').first().click();
  await pageCtx.waitForURL('**/home', { timeout: 30000 });
  for (const route of routes) {
    await pageCtx.goto(`${APP}${route}`, { waitUntil: 'domcontentloaded' });
    await pageCtx.waitForTimeout(1200);
    const info = await pageCtx.evaluate(() => ({
      vw: window.innerWidth,
      doc: document.documentElement.scrollWidth,
      body: document.body.scrollWidth,
    }));
    console.log(width, route, JSON.stringify(info), info.doc <= info.vw ? 'OK' : 'OVERFLOW');
  }
  if (width === 320) {
    await pageCtx.goto(`${APP}/home`, { waitUntil: 'domcontentloaded' });
    await pageCtx.waitForTimeout(1200);
    await pageCtx.screenshot({ path: `${S}/73-phone-320-fits.png` });
  }
  if (width === 320) {
    await pageCtx.goto(`${APP}/messages`, { waitUntil: 'domcontentloaded' });
    await pageCtx.waitForTimeout(1200);
    const empties = await pageCtx.getByText(/no conversations yet/i).count();
    console.log(width, '/messages empty-state copies:', empties, empties <= 1 ? 'OK' : 'DUPLICATED');
  }
  if (width === 390) {
    await pageCtx.goto(`${APP}/messages`, { waitUntil: 'domcontentloaded' });
    await pageCtx.waitForTimeout(1200);
    await pageCtx.screenshot({ path: `${S}/74-phone-390-messages.png` });
  }
  await pageCtx.close();
}
await browser.close();
console.log('FIT DONE');
