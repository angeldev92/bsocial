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

// The reaction picker is a popover, so whether it fits is a layout question that jsdom
// cannot answer. This opens it six times in a row at the two widths where it was reported
// broken: a panel narrowed on one open used to be measured as if that narrow width were
// its natural one on the next.

let api: APIRequestContext;
let account: Account;
let token: string;
let postId: string;

test.beforeAll(async () => {
  api = await playwrightRequest.newContext({ baseURL: BASE_URL });
  account = newAccount();
  token = await registerAndSignIn(api, account);
  const post = await api.post('/api/v1/posts', {
    headers: authorization(token),
    data: { body: `Picker fit ${Date.now()}`, visibility: 'public' },
  });
  expect(post.status(), await post.text()).toBe(201);
  postId = (await post.json()).id;
  const comment = await api.post(`/api/v1/posts/${postId}/comments`, {
    headers: authorization(token),
    data: { body: 'First comment' },
  });
  expect(comment.status(), await comment.text()).toBe(201);
});

test.afterAll(async () => {
  await api.dispose();
});

async function openThread(page: Page) {
  await page.goto(`/p/${postId}`);
  await page.getByRole('button', { name: /comment|تعليق/i }).first().click();
  const trigger = page.locator('li button[aria-expanded]').first();
  await expect(trigger).toBeVisible();
  // The thread's own fetch changes the card's height; measure only once it has landed.
  await expect(page.getByText('First comment', { exact: true })).toBeVisible();
  return trigger;
}

async function measureRepeatedOpens(page: Page, width: number) {
  const trigger = await openThread(page);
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
}

for (const width of [390, 320]) {
  test(`the comment reaction picker fits on every open at ${width}px, in both directions`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    await setLanguage(api, token, 'en');
    await signInThroughUi(page, account);
    await expect(page.locator('html')).toHaveAttribute('dir', 'ltr');
    await measureRepeatedOpens(page, width);

    // The same account, switched to Arabic the way a person switches it: the client
    // applies the account's language on the next load.
    await setLanguage(api, token, 'ar');
    await page.reload();
    await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
    await measureRepeatedOpens(page, width);
  });
}
