import { expect, test, type APIRequestContext, type Page } from '@playwright/test';

// The reaction picker is a popover, so whether it fits is a layout question that jsdom
// cannot answer. These run against a real stack at the two widths where it was reported
// broken, and open it six times in a row: a panel narrowed on one open used to be
// measured as if that narrow width were its natural one on the next.

const PASSWORD = 'Str0ngPassw0rd!';

function newAccount() {
  const suffix = Math.random().toString(36).slice(2, 8);
  return {
    displayName: 'Picker Fit',
    username: `pick${suffix}`,
    email: `picker-${suffix}@example.com`,
    password: PASSWORD,
  };
}

async function registerAndSignIn(request: APIRequestContext, account: ReturnType<typeof newAccount>) {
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
  return (await login.json()).access_token as string;
}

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

type Geometry = {
  left: number;
  right: number;
  width: number;
  height: number;
  options: { label: string; inside: boolean; tappable: boolean }[];
};

async function measurePicker(page: Page): Promise<Geometry | null> {
  // Measure after the browser has painted, so a placement React applies in a layout effect
  // and any late reflow from the thread loading are both settled.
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

for (const width of [390, 320]) {
  for (const lang of ['en', 'ar']) {
    test(`the comment reaction picker fits on every open at ${width}px (${lang})`, async ({ page, request }) => {
      const account = newAccount();
      const token = await registerAndSignIn(request, account);
      const postId = await seedPostWithComment(request, token, `Picker fit ${width} ${lang} ${Date.now()}`);

      await page.setViewportSize({ width, height: 800 });
      await page.addInitScript((language) => window.localStorage.setItem('bsocial.lang', language), lang);
      await page.goto('/login');
      await page.locator('input[type="email"]').fill(account.email);
      await page.locator('input[type="password"]').fill(account.password);
      await page.locator('button[type="submit"]').first().click();
      await page.waitForURL('**/home', { timeout: 30_000 });

      await page.goto(`/p/${postId}`);
      await page.getByRole('button', { name: /comment|تعليق/i }).first().click();

      const trigger = page.locator('li button[aria-expanded]').first();
      await expect(trigger).toBeVisible();
      // The thread's own fetch changes the card's height; measure only once it has landed.
      await expect(page.getByText('First comment', { exact: true })).toBeVisible();
      await page.waitForLoadState('networkidle');
      const picker = page.locator('[role="group"]').filter({ has: page.locator('button[aria-pressed]') }).first();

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
