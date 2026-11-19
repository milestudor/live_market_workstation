import { test, expect } from '@playwright/test';

test('record Part 4.2 walkthrough', async ({ browser }) => {
  test.setTimeout(90000);
  const context = await browser.newContext({
    viewport: { width: 1280, height: 900 },
    recordVideo: { dir: '../work/demo', size: { width: 1280, height: 900 } },
  });
  const page = await context.newPage();
  const caption = text => page.evaluate(value => {
    let label = document.getElementById('demo-caption');
    if (!label) {
      label = document.createElement('div');
      label.id = 'demo-caption';
      label.style.cssText = 'position:fixed;inset:auto 0 0;z-index:9999;background:#111722f5;color:white;padding:18px 48px;text-align:center;font:600 20px/1.35 system-ui;pointer-events:none';
      document.body.append(label);
    }
    label.textContent = value;
  }, text);
  try {
    await page.goto('http://127.0.0.1:8010/');
    await expect(page.getByLabel('Moving averages and crossover')).toContainText('Completed');
    await caption('Meridian · Assignment 4.2 | Recorded with a synthetic test fixture');
    await page.waitForTimeout(5500);
    await caption('Blue SMA 5 and amber SMA 20 summarize past candle closes. Forming signals can change. Orders require a completed one-minute candle.');
    await page.waitForTimeout(8500);
    await page.getByRole('button', { name: 'Run backtest' }).click();
    await expect(page.getByRole('cell', { name: 'filled', exact: true }).first()).toBeVisible();
    await page.getByRole('heading', { name: 'Order & fill history' }).evaluate(el => el.scrollIntoView({block:'center'}));
    await caption('The backtest shows equity, realized and unrealized P&L, and the order ledger. A fill must use an eligible receipt after its decision.');
    await page.waitForTimeout(10000);
    await caption('Verification: a bulk historical import can warm the averages. Its earlier candles cannot create orders before the batch was received.');
    await page.waitForTimeout(8500);
    await page.getByRole('button', { name: 'Start paper session' }).click();
    await expect(page.getByText('Paper session · orders from new receipts only', { exact: false })).toBeVisible();
    await caption('Paper mode starts a separate $10,000 account. Only newly received observations can trigger orders.');
    await page.waitForTimeout(8500);
  } finally {
    await context.close();
  }
});
