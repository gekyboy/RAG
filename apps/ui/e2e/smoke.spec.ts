import { test, expect } from '@playwright/test';

test.describe('UI Smoke', () => {
  test('home loads and basic controls are present', async ({ page }) => {
    await page.goto('/');
    await expect(page.getByRole('heading', { name: 'RAG Local UI' })).toBeVisible();

    const input = page.getByRole('textbox', { name: 'Your question' });
    await expect(input).toBeVisible();

    await input.click();
    await input.type('Ciao, questo è un test');
    const sendBtn = page.getByRole('button', { name: 'Send' });
    await expect(sendBtn).toBeEnabled();

    const stopBtn = page.getByRole('button', { name: 'Stop' });
    await expect(stopBtn).toBeDisabled();
  });
});
