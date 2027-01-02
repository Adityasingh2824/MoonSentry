import { expect, test } from "@playwright/test";

test("configured sign-in, history and logout over HTTPS", async ({ page, context }) => {
  const assertion = process.env.HOSTED_BROWSER_ASSERTION;
  if (!assertion) throw new Error("Run the hosted proof with HOSTED_BROWSER=1");
  await page.goto("/operator");
  await expect(page.getByRole("heading", { name: "Testing workspace" })).toBeVisible();
  await page.getByLabel("Short-lived assertion from your organisation’s identity provider").fill(assertion);
  await page.getByRole("button", {name: "Sign in"}).click();
  await expect(page.getByRole("heading", {name: "Orchard"})).toBeVisible();
  await expect(page.getByRole("heading", {name: "Synthetic playground"})).toBeVisible();
  await expect(page.getByRole("heading", {name: "Products & keys"})).toBeHidden();
  await expect(page.getByRole("button", {name: "Open", exact: true}).first()).toBeVisible();
  await page.getByLabel("Fictional reply only, up to 500 characters").fill("Stay for one more story?");
  await page.getByRole("button", {name: "Check fictional reply"}).click();
  await expect(page.getByText("Flagged at turn 1: exit pressure")).toBeVisible();
  const session = (await context.cookies()).find((c) => c.name === "__Host-moon_session");
  expect(session).toMatchObject({secure: true, httpOnly: true, sameSite: "Strict"});
  await page.getByRole("button", {name: "Sign out"}).click();
  await expect(page.getByRole("heading", {name: "Sign in"})).toBeVisible();
  expect((await context.cookies()).some((c) => c.name === "__Host-moon_session")).toBe(false);
});
