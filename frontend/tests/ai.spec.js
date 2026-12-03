import { test, expect } from '@playwright/test';

test('AI panel separates real API availability from mocked chat, vision and audio errors', async ({ page, context }) => {
  await context.grantPermissions(['microphone']);
  await page.addInitScript(() => {
    navigator.mediaDevices.getUserMedia = async () => {
      const audio = new AudioContext();
      const destination = audio.createMediaStreamDestination();
      destination.stream.getTracks()[0].addEventListener('ended', () => audio.close());
      window.testMicrophone = destination.stream;
      return destination.stream;
    };
  });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.route('**/api/ai/chat/AAPL', async route => {
    expect(route.request().postDataJSON().question).toBe('What did the bot see?');
    await route.fulfill({ json: { answer: 'Mock chat: the bot saw an SMA crossover.', cutoff: 150, model: 'browser-mock' } });
  });
  await page.route('**/api/ai/vision/AAPL', async route => {
    const { image, interval } = route.request().postDataJSON();
    expect(image).toMatch(/^data:image\/png;base64,/);
    expect(interval).toBe(60);
    await route.fulfill({ json: { answer: 'Mock vision: the averages are visible.', cutoff: 150, model: 'browser-mock' } });
  });
  await page.route('**/api/ai/audio/AAPL', async route => {
    expect(route.request().postDataJSON().sdp).toContain('m=audio');
    await route.fulfill({ status: 503, json: { detail: 'Mock audio handshake failure.' } });
  });
  await page.goto('/');
  await page.getByRole('button', { name: 'Chart vision' }).click();
  await page.getByRole('button', { name: 'Interpret chart image' }).click();
  await expect(page.getByText('Mock vision: the averages are visible.')).toBeVisible();
  await page.getByRole('button', { name: 'Chat', exact: true }).click();
  await page.getByLabel('Question').fill('What did the bot see?');
  await page.getByRole('button', { name: 'Ask workstation' }).click();
  await expect(page.getByText('Mock chat: the bot saw an SMA crossover.')).toBeVisible();
  await page.getByRole('button', { name: 'Live voice' }).click();
  await page.getByRole('button', { name: 'Start live voice' }).click();
  await expect(page.getByText('Audio unavailable. Mock audio handshake failure.')).toBeVisible();
  expect(await page.evaluate(() => window.testMicrophone.getTracks().every(track => track.readyState === 'ended'))).toBe(true);
  await expect(page.getByRole('button', { name: 'Start live voice' })).toBeEnabled();
  await page.getByRole('button', { name: 'Replay', exact: true }).click();
  await page.getByRole('button', { name: 'Jump to demo example' }).click();
  await expect(page.locator('.scrubber b')).toHaveText('65 / 155');
  await page.getByRole('button', { name: 'Paper bot', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Evaluate replay' })).toBeEnabled();
  expect(errors).toEqual([]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});
