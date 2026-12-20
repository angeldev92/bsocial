import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { expect, request as playwrightRequest, test, type APIRequestContext, type Page } from '@playwright/test';
import {
  BASE_URL,
  authorization,
  measurePicker,
  newAccount,
  pickerLocator,
  registerAndSignIn,
  setLanguage,
  signInThroughUi,
  type Account,
} from './support';

// A reel card clips its own overflow, and with a single comment the panel inside it is
// short, so the picker was cut off at the card's bottom edge and the last options sent
// nothing. This seeds exactly that shape - one reel, one comment - and taps every option
// for real, checking the reaction reached the server rather than only that the button
// looked tappable.

const REEL_FIXTURE = readFileSync(fileURLToPath(new URL('./fixtures/reel.mp4', import.meta.url)));
const KINDS = ['like', 'love', 'haha', 'wow', 'sad', 'angry'] as const;

let api: APIRequestContext;
let account: Account;
let token: string;
let reelId: string;

test.beforeAll(async () => {
  api = await playwrightRequest.newContext({ baseURL: BASE_URL });
  account = newAccount('reel');
  token = await registerAndSignIn(api, account);

  const media = await api.post('/api/v1/media/attachments', {
    headers: authorization(token),
    multipart: { file: { name: 'reel.mp4', mimeType: 'video/mp4', buffer: REEL_FIXTURE } },
  });
  expect(media.status(), await media.text()).toBe(201);
  const mediaId = (await media.json()).id as string;

  const reel = await api.post('/api/v1/reels', {
    headers: authorization(token),
    data: { media_id: mediaId, caption: `One comment ${Date.now()}`, visibility: 'public' },
  });
  expect(reel.status(), await reel.text()).toBe(201);
  reelId = (await reel.json()).id as string;

  const comment = await api.post(`/api/v1/reels/${reelId}/comments`, {
    headers: authorization(token),
    data: { body: 'Only comment' },
  });
  expect(comment.status(), await comment.text()).toBe(201);
});

test.afterAll(async () => {
  await api.dispose();
});

async function reactionOnServer() {
  const listing = await api.get(`/api/v1/reels/${reelId}/comments`, { headers: authorization(token) });
  const items = (await listing.json()).items as { my_reaction: string | null }[];
  return items[0]?.my_reaction ?? null;
}

async function openReelComments(page: Page) {
  await page.goto('/reels');
  const card = page.locator('article').first();
  await card.getByRole('button', { name: /comments|التعليقات/i }).first().click();
  const trigger = page.locator('li button[aria-expanded]').first();
  await expect(trigger).toBeVisible();
  await expect(page.getByText('Only comment', { exact: true })).toBeVisible();
  return trigger;
}

async function tapEveryKind(page: Page) {
  const trigger = await openReelComments(page);
  const picker = pickerLocator(page);
  for (const [index, kind] of KINDS.entries()) {
    await trigger.click();
    await expect(picker, `${kind}: picker did not open`).toBeVisible();

    const geometry = await measurePicker(page);
    expect(geometry, `${kind}: rendered no picker`).not.toBeNull();
    const option = geometry!.options[index];
    expect(option.inside, `${kind}: option outside the viewport`).toBe(true);
    expect(option.tappable, `${kind}: option is not tappable`).toBe(true);

    await picker.getByRole('button').nth(index).click();
    await expect(picker, `${kind}: picker did not close`).toBeHidden();
    // The tap has to have reached the API, not just closed the popover.
    await expect
      .poll(reactionOnServer, { message: `${kind} never reached the server`, intervals: [200, 500, 1000] })
      .toBe(kind);
    await expect(trigger, `${kind}: focus did not return to the trigger`).toBeFocused();
  }
}

for (const width of [390, 320]) {
  test(`every reaction kind works on a reel with one comment at ${width}px, in both directions`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height: 800 });
    await setLanguage(api, token, 'en');
    await signInThroughUi(page, account);
    await expect(page.locator('html')).toHaveAttribute('dir', 'ltr');
    // The feed is newest first, so the reel seeded here is the card under test.
    const feed = await api.get('/api/v1/reels?scope=discover', { headers: authorization(token) });
    expect(((await feed.json()).items as { id: string }[])[0].id).toBe(reelId);
    await tapEveryKind(page);

    await setLanguage(api, token, 'ar');
    await page.reload();
    await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
    await tapEveryKind(page);
  });
}
