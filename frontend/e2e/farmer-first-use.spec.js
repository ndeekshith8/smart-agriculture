import { test, expect } from "@playwright/test";

const farmerSession = {
  access_token: "browser-test-access",
  refresh_token: "browser-test-refresh",
  expires_in: 900,
  user: {
    id: "browser-farmer-1",
    full_name: "Ravi Kumar",
    phone_number: "+919876543210",
    email: null,
    role: "farmer",
    account_status: "active",
    is_phone_verified: false,
    is_email_verified: false,
    preferred_language: "en",
  },
};

const savedPlot = {
  id: "browser-plot-1",
  soil_type: "red",
  water_source: "borewell",
  village: "Chinna Ganjam",
  mandal: "Chirala",
  district: "Bapatla",
  state: "Andhra Pradesh",
};

const savedCrop = {
  id: "browser-crop-1",
  crop_name: "Paddy",
  variety: null,
  season: "kharif",
  cultivation_date: "2026-12-01",
  expected_harvest_date: null,
  status: "active",
};

test("farmer can register, add farm details and start crop progress", async ({ page }) => {
  const requests = [];
  await page.addInitScript(() => {
    sessionStorage.setItem("sa_language", "en");
  });
  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const method = request.method();
    requests.push({ path: url.pathname, method });

    if (url.pathname.endsWith("/auth/register") && method === "POST") {
      await route.fulfill({ status: 201, contentType: "application/json", body: JSON.stringify(farmerSession) });
      return;
    }
    if (url.pathname.endsWith("/farmer/plots") && method === "GET") {
      await route.fulfill({ status: 200, contentType: "application/json", body: "[]" });
      return;
    }
    if (url.pathname.endsWith("/farmer/plots") && method === "POST") {
      await route.fulfill({ status: 201, contentType: "application/json", body: JSON.stringify(savedPlot) });
      return;
    }
    if (url.pathname.endsWith("/farmer/plots/browser-plot-1/crop-cycles") && method === "POST") {
      await route.fulfill({ status: 201, contentType: "application/json", body: JSON.stringify(savedCrop) });
      return;
    }
    await route.fulfill({ status: 500, contentType: "application/json", body: JSON.stringify({ detail: "Unexpected test API request" }) });
  });

  await page.goto("/");
  await page.getByLabel("Full name").fill("Ravi Kumar");
  await page.getByLabel("Mobile number").fill("+919876543210");
  await page.getByLabel("Password").fill("StrongPass123!");
  await page.getByRole("checkbox", { name: "I agree to the terms and privacy notice." }).check();
  await page.getByRole("button", { name: "Create farmer account" }).click();

  await expect(page.getByText("Tell us about your farm")).toBeVisible();
  await page.getByLabel("What type of soil do you have?").selectOption("red");
  await page.getByLabel("What is your water source?").selectOption("borewell");
  await page.getByLabel("Village").fill("Chinna Ganjam");
  await page.getByLabel("Mandal / Taluk").fill("Chirala");
  await page.getByLabel("District").fill("Bapatla");
  await page.getByLabel("State").fill("Andhra Pradesh");
  await page.getByRole("button", { name: "Save farm details" }).click();

  await expect(page.getByRole("heading", { name: "Which crop are you growing?" })).toBeVisible();
  await page.getByLabel("Crop").selectOption("Paddy");
  await page.getByLabel("Growing season").selectOption("kharif");
  await page.getByLabel("Cultivation date").fill("2026-12-01");
  await page.getByRole("button", { name: "Start crop progress" }).click();

  await expect(page.getByText("Paddy")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Crop progress" })).toBeVisible();
  expect(requests).toEqual(expect.arrayContaining([
    { path: "/api/v1/auth/register", method: "POST" },
    { path: "/api/v1/farmer/plots", method: "GET" },
    { path: "/api/v1/farmer/plots", method: "POST" },
    { path: "/api/v1/farmer/plots/browser-plot-1/crop-cycles", method: "POST" },
  ]));
});
