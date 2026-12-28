import { test } from '@playwright/test';
import { expectCancelReturnsTo } from '../cancel';

test('cancel on password reset does not submit a completed form', async ({ page }) => {
  await page.goto('/login/');
  await page.getByRole('link', { name: 'Lost password?' }).click();
  await page.getByRole('main').getByLabel('Email:').fill('someone@example.com');
  await expectCancelReturnsTo(page, '/login/');
});
