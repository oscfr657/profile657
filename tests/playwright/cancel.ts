import { expect, type Page } from '@playwright/test';

/**
 * Clicks Cancel and checks that the browser returns to `previousUrl` without a POST.
 * A POST is answered here and never reaches Django, so nothing is changed or sent.
 */
export async function expectCancelReturnsTo(page: Page, previousUrl: string) {
  let posts = 0;
  await page.route('**/*', async (route) => {
    if (route.request().method() !== 'POST') return route.fallback();
    posts++;
    await route.fulfill({ status: 204 });
  });
  await page.getByRole('main').getByRole('button', { name: 'Cancel' }).click();

  await expect.poll(() => posts > 0 || page.url().endsWith(previousUrl)).toBe(true);
  expect(posts, 'Cancel must not submit the form').toBe(0);
  await expect(page).toHaveURL(previousUrl);
  await page.unroute('**/*');
}
