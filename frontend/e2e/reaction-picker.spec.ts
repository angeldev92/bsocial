import { expect, test, type APIRequestContext } from '@playwright/test';
import { measurePicker, newAccount, pickerLocator, registerAndSignIn, signInThroughUi } from './support';

// The reaction picker is a popover, so whether it fits is a layout question that jsdom
// cannot answer. These run against a real stack at the two widths where it was reported
// broken, and open it six times in a row: a panel narrowed on one open used to be
// measured as if that narrow width were its natural one on the next.

async function seedPostWithComment(request: APIRequestContext, token: string, body: string) {
  const headers = { authorization: `Bearer ${token}` };
  const post = await request.post('/api/v1/posts', { headers, data: { body, visibility: 'public' } });
  expect(post.status(), await post.text()).toBe(201);
  const created = await post.json();
  const comment = await request.post(`/api/v1/posts/${created.id}/comments`, {
    headers,
    data: { body: 'First comment' },
  });
  expect(comment.status(), await comment.text()).toBe(201);
  return created.id as string;
}

for (const width of [390, 320]) {
  for (const lang of ['en', 'ar'] as const) {
    test(`the comment reaction picker fits on every open at ${width}px (${lang})`, async ({ page, request }) => {
      const account = newAccount();
      const token = await registerAndSignIn(request, account, lang);
      const postId = await seedPostWithComment(request, token, `Picker fit ${width} ${lang} ${Date.now()}`);

      await page.setViewportSize({ width, height: 800 });
      await signInThroughUi(page, account);
      // The account's language decides the direction, so this is the check that the run
      // really is in the language it claims to be.
      await expect(page.locator('html')).toHaveAttribute('dir', lang === 'ar' ? 'rtl' : 'ltr');

      await page.goto(`/p/${postId}`);
      await page.getByRole('button', { name: /comment|تعليق/i }).first().click();

      const trigger = page.locator('li button[aria-expanded]').first();
      await expect(trigger).toBeVisible();
      // The thread's own fetch changes the card's height; measure only once it has landed.
      await expect(page.getByText('First comment', { exact: true })).toBeVisible();
      await page.waitForLoadState('networkidle');

      const picker = pickerLocator(page);
      const layouts: string[] = [];
      for (let open = 1; open <= 6; open += 1) {
        await trigger.click();
        await expect(picker, `open ${open}`).toBeVisible();
        const geometry = await measurePicker(page);
        expect(geometry, `open ${open} rendered no picker`).not.toBeNull();
        expect(geometry!.options, `open ${open}`).toHaveLength(6);
        expect(geometry!.left, `open ${open}: left edge off-screen`).toBeGreaterThanOrEqual(-0.5);
        expect(geometry!.right, `open ${open}: right edge off-screen`).toBeLessThanOrEqual(width + 0.5);
        for (const option of geometry!.options) {
          expect(option.inside, `open ${open}: ${option.label} outside the viewport`).toBe(true);
          expect(option.tappable, `open ${open}: ${option.label} is not tappable`).toBe(true);
        }
        layouts.push(`${Math.round(geometry!.left)}x${Math.round(geometry!.width)}`);

        await page.keyboard.press('Escape');
        await expect(picker, `open ${open} did not close`).toBeHidden();
        await expect(trigger, `open ${open} did not return focus`).toBeFocused();
      }

      // Every open lays out the same way: no width from an earlier open leaks into the next.
      expect(new Set(layouts).size, `layout changed between opens: ${layouts.join(', ')}`).toBe(1);
    });
  }
}
