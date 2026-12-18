import { expect, test, type APIRequestContext } from '@playwright/test';

// The three things a person actually does first. Every run creates fresh accounts and
// unique post text, so a shared database never lets an old row pass for a new one.

const PASSWORD = 'Str0ngPassw0rd!';

function newAccount() {
  const suffix = Math.random().toString(36).slice(2, 8);
  return {
    displayName: 'End To End',
    username: `e2e${suffix}`,
    email: `e2e-${suffix}@example.com`,
    password: PASSWORD,
  };
}

async function registerThroughApi(request: APIRequestContext, account: ReturnType<typeof newAccount>) {
  const response = await request.post('/api/v1/auth/register', {
    data: {
      email: account.email,
      username: account.username,
      display_name: account.displayName,
      password: account.password,
    },
  });
  expect(response.status(), await response.text()).toBe(201);
}

test('a new account signs up, posts, and the post survives a reload', async ({ page }) => {
  const account = newAccount();
  const body = `End-to-end post ${Date.now()}`;

  await page.goto('/register');
  await page.locator('input[autocomplete="name"]').fill(account.displayName);
  await page.locator('input[autocomplete="username"]').fill(account.username);
  await page.locator('input[type="email"]').fill(account.email);
  await page.locator('input[type="password"]').fill(account.password);
  await page.locator('button[type="submit"]').first().click();

  await page.waitForURL('**/home', { timeout: 30_000 });
  await expect(page.locator('#composer-body')).toBeVisible();

  await page.locator('#composer-body').fill(body);
  const composer = page.locator('form').filter({ has: page.locator('#composer-body') });
  await composer.getByRole('button', { name: /^(post|نشر)$/i }).click();

  await expect(page.getByText(body, { exact: true })).toBeVisible({ timeout: 20_000 });

  // The post came from the database, not from component state: a full reload shows it.
  await page.reload();
  await expect(page.getByText(body, { exact: true })).toBeVisible({ timeout: 20_000 });
});

test('a signed-out visitor is sent to the sign-in page', async ({ page }) => {
  await page.goto('/home');
  // The guard keeps where you were going in `next`, so the URL is /login?next=%2Fhome.
  await page.waitForURL(/\/login(\?|$)/, { timeout: 20_000 });
  await expect(page.locator('input[type="email"]')).toBeVisible();
});

test('a wrong password is refused and the person stays on the sign-in page', async ({ page, request }) => {
  const account = newAccount();
  await registerThroughApi(request, account);

  await page.goto('/login');
  await page.locator('input[type="email"]').fill(account.email);
  await page.locator('input[type="password"]').fill('WrongPassw0rd!');
  await page.locator('button[type="submit"]').first().click();

  await expect(page.getByRole('alert')).toBeVisible({ timeout: 20_000 });
  await expect(page).toHaveURL(/\/login(\?|$)/);
});
