import { expect, test } from '@playwright/test'

test.describe('Grievance360 AI Portals E2E', () => {
  test('Public home, live services directory, and grievance tracking', async ({ page }) => {
    await page.goto('/')
    await expect(page.getByText('Your Voice. Our Responsibility.')).toBeVisible()

    await page.getByRole('link', { name: 'Services' }).first().click()
    await expect(page.getByText('Departments & Service Directory')).toBeVisible()
    await expect(page.getByText('D001')).toBeVisible()

    await page.getByRole('link', { name: 'Track Grievance' }).first().click()
    await page.getByRole('button', { name: 'Fill Sample ID' }).click()
    await page.getByRole('button', { name: 'Track Now' }).click()
    await expect(page.getByText('GRV-2026-001001')).toBeVisible()
  })

  test('Citizen login and AI Assistant inquiry vs draft flow', async ({ page }) => {
    await page.goto('/login?portal=citizen')
    await page.getByText('citizen@grievance360.demo').click()
    await page.getByRole('button', { name: /Sign In to Citizen Portal/i }).click()
    await expect(page).toHaveURL(/\/citizen\/dashboard/)

    await page.getByRole('link', { name: 'AI Assistant' }).first().click()
    await page.getByPlaceholder(/Ask a question/i).fill('Education Department')
    await page.getByRole('button', { name: 'Send' }).click()
    await expect(page.getByText(/Education/i).first()).toBeVisible()
  })

  test('Officer login, Human Review Queue, and Proactive SLA Scan', async ({ page }) => {
    await page.goto('/login?portal=staff')
    await page.getByText('officer@grievance360.demo').first().click()
    await page.getByRole('button', { name: /Sign In to Officer \/ Admin Portal/i }).click()
    await expect(page).toHaveURL(/\/officer\/dashboard/)

    await page.getByRole('link', { name: 'SLA & Escalations' }).first().click()
    await page.getByRole('button', { name: /Run Proactive SLA Breach Scan/i }).click()
    await expect(page.getByText(/Scanned/i)).toBeVisible()
  })

  test('Admin login and AI Agent Monitor & Webhook Log', async ({ page }) => {
    await page.goto('/login?portal=staff')
    await page.getByText('admin@grievance360.demo').click()
    await page.getByRole('button', { name: /Sign In to Officer \/ Admin Portal/i }).click()
    await expect(page).toHaveURL(/\/admin\/dashboard/)

    await page.getByRole('link', { name: 'AI Agents Monitor' }).first().click()
    await expect(page.getByText('Simulated Webhook Dispatch Log')).toBeVisible()
  })
})
