import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { expect, test, type APIRequestContext } from '@playwright/test';
import { measurePicker, newAccount, pickerLocator, registerAndSignIn, signInThroughUi } from './support';

// A reel card clips its own overflow, and with a single comment the panel inside it is
// short, so the picker was cut off at the card's bottom edge and the last options sent
// nothing. This seeds exactly that shape - one reel, one comment - and taps every option
// for real, checking the reaction reached the server rather than only that the button
// looked tappable.

const REEL_FIXTURE = readFileSync(fileURLToPath(new URL('./fixtures/reel.mp4', import.meta.url)));

async function seedReelWithOneComment(request: APIRequestContext, token: string) {
  const headers = { authorization: `Bearer ${token}` };
  const media = await request.post('/api/v1/media/attachments', {
    headers,
    multipart: { file: { name: 'reel.mp4', mimeType: 'video/mp4', buffer: REEL_FIXTURE } },
  });
  expect(media.status(), await media.text()).toBe(201);
  const mediaId = (await media.json()).id as string;

  const reel = await request.post('/api/v1/reels', {
    headers,
    data: { media_id: mediaId, caption: `One comment ${Date.now()}`, visibility: 'public' },
  });
  expect(reel.status(), await reel.text()).toBe(201);
  const reelId = (await reel.json()).id as string;

  const comment = await request.post(`/api/v1/reels/${reelId}/comments`, {
    headers,
    data: { body: 'Only comment' },
  });
  expect(comment.status(), await comment.text()).toBe(201);
  return reelId;
}

async function reactionOnServer(request: APIRequestContext, token: string, reelId: string) {
  const listing = await request.get(`/api/v1/reels/${reelId}/comments`, {
    headers: { authorization: `Bearer ${token}` },
  });
  const items = (await listing.json()).items as { my_reaction: string | null }[];
  return items[0]?.my_reaction ?? null;
}

const KINDS = ['like', 'love', 'haha', 'wow', 'sad', 'angry'] as const;

for (const width of [390, 320]) {
  for (const lang of ['en', 'ar'] as const) {
    test(`every reaction kind works on a reel with one comment at ${width}px (${lang})`, async ({
      page,
      request,
    }) => {
      const account = newAccount('reel');
      const token = await registerAndSignIn(request, account, lang);
      const reelId = await seedReelWithOneComment(request, token);

      await page.setViewportSize({ width, height: 800 });
      await signInThroughUi(page, account);
      await expect(page.locator('html')).toHaveAttribute('dir', lang === 'ar' ? 'rtl' : 'ltr');

      // The feed is newest first, so the reel seeded here is the card under test.
      const feed = await request.get('/api/v1/reels?scope=discover', {
        headers: { authorization: `Bearer ${token}` },
      });
      expect(((await feed.json()).items as { id: string }[])[0].id).toBe(reelId);

      await page.goto('/reels');
      const card = page.locator('article').first();
      await card.getByRole('button', { name: /comments|التعليقات/i }).first().click();

      const trigger = page.locator('li button[aria-expanded]').first();
      await expect(trigger).toBeVisible();
      await expect(page.getByText('Only comment', { exact: true })).toBeVisible();
      await page.waitForLoadState('networkidle');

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
          .poll(() => reactionOnServer(request, token, reelId), { message: `${kind} never reached the server` })
          .toBe(kind);
        await expect(trigger, `${kind}: focus did not return to the trigger`).toBeFocused();
      }
    });
  }
}
