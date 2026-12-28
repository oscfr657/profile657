import { test, expect } from '@playwright/test';
import { expectCancelReturnsTo } from '../cancel';
import { newUser, SignupPage } from '../signup-page';

let signup: SignupPage;

test.beforeEach(async ({ page }) => {
  signup = new SignupPage(page);
  await signup.goto();
});

test.describe('form', () => {
  test('shows all fields and buttons', async ({ page }) => {
    await expect(page).toHaveURL('/signup/');
    await expect(signup.heading).toBeVisible();
    await expect(signup.username).toBeFocused();
    await expect(signup.email).toHaveAttribute('type', 'email');
    await expect(signup.password).toHaveAttribute('type', 'password');
    await expect(signup.confirmation).toHaveAttribute('type', 'password');
    await expect(signup.submitButton).toBeEnabled();
    await expect(signup.cancelButton).toBeEnabled();
  });

  test('is linked from the login page', async ({ page }) => {
    await page.goto('/login/');
    await page.getByRole('main').getByRole('link', { name: 'Here' }).click();
    await expect(page).toHaveURL('/signup/');
    await expect(signup.heading).toBeVisible();
  });
});

test.describe('browser validation', () => {
  for (const field of ['username', 'email', 'password', 'confirmation'] as const) {
    test(`requires ${field}`, async ({ page }) => {
      let posts = 0;
      page.on('request', (request) => {
        if (request.method() === 'POST') posts++;
      });
      await signup.fill({ ...newUser(), confirmation: 'Kx9!vRtq27Lm', [field]: '' });
      await signup.submit();

      await expect(signup[field]).toBeFocused();
      await expect(signup[field]).toHaveJSProperty('validity.valueMissing', true);
      expect(posts).toBe(0);
    });
  }

  test('rejects an email without @', async () => {
    await signup.fill({ ...newUser(), email: 'not-an-email' });
    await signup.submit();

    await expect(signup.email).toBeFocused();
    await expect(signup.email).toHaveJSProperty('validity.typeMismatch', true);
  });

  test('limits the username to 150 characters', async () => {
    await signup.username.pressSequentially('a'.repeat(155));
    await expect(signup.username).toHaveValue('a'.repeat(150));
  });
});

test.describe('server validation', () => {
  test('requires every field', async () => {
    await signup.disableBrowserValidation();
    await signup.submit();
    await expect(signup.errors).toHaveText(Array(4).fill('This field is required.'));
  });

  test('rejects an invalid email', async () => {
    await signup.disableBrowserValidation();
    await signup.fill({ ...newUser(), email: 'a@b' });
    await signup.submit();
    await expect(signup.errors).toHaveText(['Enter a valid email address.']);
    await expect(signup.email).toHaveAttribute('aria-invalid', 'true');
  });

  test('rejects invalid characters in the username', async () => {
    await signup.fill({ ...newUser(), username: 'bad user!' });
    await signup.submit();
    await expect(signup.errors).toHaveText([/^Enter a valid username\./]);
    await expect(signup.username).toHaveAttribute('aria-invalid', 'true');
  });

  test('rejects different passwords and keeps only the non-secret values', async ({ page }) => {
    const user = newUser();
    await signup.fill({ ...user, confirmation: 'Another-9!vRtq' });
    await signup.submit();

    await expect(signup.errors).toHaveText(['The two password fields didn’t match.']);
    await expect(page).toHaveURL('/signup/');
    await expect(signup.username).toHaveValue(user.username);
    await expect(signup.email).toHaveValue(user.email);
    await expect(signup.password).toBeEmpty();
    await expect(signup.confirmation).toBeEmpty();
  });

  const weakPasswords = [
    { name: 'too short', password: 'xQ7!z', errors: [/^This password is too short\./] },
    {
      name: 'common and numeric',
      password: '12345678',
      errors: ['This password is too common.', 'This password is entirely numeric.'],
    },
  ];
  for (const { name, password, errors } of weakPasswords) {
    test(`rejects a password that is ${name}`, async () => {
      await signup.fill({ ...newUser(), password });
      await signup.submit();
      await expect(signup.errors).toHaveText(errors);
    });
  }

  test('rejects a password that is too similar to the username', async () => {
    const user = newUser();
    await signup.fill({ ...user, email: 'someone@example.com', password: user.username });
    await signup.submit();
    await expect(signup.errors).toHaveText(['The password is too similar to the username.']);
  });
});

test.describe('cancel', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login/');
    await signup.goto();
  });

  test('returns to the previous page from an empty form', async ({ page }) => {
    await signup.cancelButton.click();
    await expect(page).toHaveURL('/login/');
  });

  test('does not submit a completed form', async ({ page }) => {
    await signup.fill(newUser());
    await expectCancelReturnsTo(page, '/login/');
  });
});

// Creates one real account in the database, and uses one invite if the active Key has a limit.
test('new user can sign up, log in and not reuse the username', { tag: '@creates-user' }, async ({ page }) => {
  const user = newUser();
  const main = page.getByRole('main');

  await test.step('sign up', async () => {
    await signup.fill(user);
    await signup.submit();
    await expect(page).toHaveURL('/login/');
  });

  await test.step('the username is taken', async () => {
    await signup.goto();
    await signup.fill({ ...newUser(), username: user.username });
    await signup.submit();
    await expect(signup.errors).toHaveText(['A user with that username already exists.']);
  });

  await test.step('log in', async () => {
    await page.goto('/login/');
    await main.getByLabel('Username:').fill(user.username);
    await main.getByLabel('Password:').fill(user.password);
    await main.getByRole('button', { name: 'login', exact: true }).click();
    await expect(page).toHaveURL('/profile/');
  });

  await test.step('cancel on update email does not submit the form', async () => {
    await page.goto('/update-email/');
    await main.getByLabel('E-mail:').fill('changed@example.com');
    await expectCancelReturnsTo(page, '/profile/');
  });

  await test.step('a logged in user is redirected away from signup', async () => {
    await signup.goto();
    await expect(page).toHaveURL('/profile/');
  });
});
