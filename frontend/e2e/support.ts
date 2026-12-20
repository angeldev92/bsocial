import { expect, type APIRequestContext, type Page } from '@playwright/test';

// Shared setup for the reaction picker specs. The picker is a popover, so whether it fits
// and whether its options can be tapped are layout questions that jsdom cannot answer:
// these helpers exist to measure them in a real browser against a real stack.

export const PASSWORD = 'Str0ngPassw0rd!';

export function newAccount(prefix = 'pick') {
  const suffix = Math.random().toString(36).slice(2, 8);
  return {
    displayName: 'Picker Fit',
    username: `${prefix}${suffix}`,
    email: `${prefix}-${suffix}@example.com`,
    password: PASSWORD,
  };
}

/**
 * Registers an account and signs it in through the API.
 *
 * The language is set on the account, not in localStorage: the client applies
 * `settings.language` on sign-in, so a localStorage preference is overwritten and an
 * "Arabic" run would silently measure the English layout.
 */
export async function registerAndSignIn(
  request: APIRequestContext,
  account: ReturnType<typeof newAccount>,
  language: 'en' | 'ar' = 'en',
) {
  const registered = await request.post('/api/v1/auth/register', {
    data: {
      email: account.email,
      username: account.username,
      display_name: account.displayName,
      password: account.password,
    },
  });
  expect(registered.status(), await registered.text()).toBe(201);
  const login = await request.post('/api/v1/auth/login', {
    data: { email: account.email, password: account.password },
  });
  expect(login.status(), await login.text()).toBe(200);
  const token = (await login.json()).access_token as string;
  const settings = await request.patch('/api/v1/me/settings', {
    headers: { authorization: `Bearer ${token}` },
    data: { language },
  });
  expect(settings.status(), await settings.text()).toBe(200);
  return token;
}

export async function signInThroughUi(page: Page, account: ReturnType<typeof newAccount>) {
  await page.goto('/login');
  await page.locator('input[type="email"]').fill(account.email);
  await page.locator('input[type="password"]').fill(account.password);
  await page.locator('button[type="submit"]').first().click();
  await page.waitForURL('**/home', { timeout: 30_000 });
}

/** The picker itself, as opposed to the tally group, which has no pressed option. */
export function pickerLocator(page: Page) {
  return page.locator('[role="group"]').filter({ has: page.locator('button[aria-pressed]') }).first();
}

export type Geometry = {
  left: number;
  right: number;
  width: number;
  height: number;
  options: { label: string; inside: boolean; tappable: boolean }[];
};

/** Measures the open picker and hit-tests every option, after the browser has painted. */
export async function measurePicker(page: Page): Promise<Geometry | null> {
  await page.evaluate(
    () => new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))),
  );
  return page.evaluate(() => {
    const group = Array.from(document.querySelectorAll('[role="group"]')).find((element) =>
      element.querySelector('button[aria-pressed]'),
    );
    if (!group) return null;
    const box = group.getBoundingClientRect();
    const options = Array.from(group.querySelectorAll('button')).map((option) => {
      const rect = option.getBoundingClientRect();
      const hit = document.elementFromPoint(rect.left + rect.width / 2, rect.top + rect.height / 2);
      return {
        label: option.getAttribute('aria-label') ?? '',
        inside:
          rect.left >= -0.5 &&
          rect.right <= window.innerWidth + 0.5 &&
          rect.top >= -0.5 &&
          rect.bottom <= window.innerHeight + 0.5,
        tappable: Boolean(hit && (option === hit || option.contains(hit))),
      };
    });
    return { left: box.left, right: box.right, width: box.width, height: box.height, options };
  });
}
