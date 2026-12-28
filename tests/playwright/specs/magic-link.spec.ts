import { test, expect } from '@playwright/test';

test('an invalid magic login link shows an error on the login page', async ({ page }) => {
  await page.goto('/login/magic/invalid-token/');
  await expect(page).toHaveURL('/login/');
  await expect(page.getByText('The login link is invalid or expired.')).toBeVisible();
});
