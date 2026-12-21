import { test, expect } from "@playwright/test";

const farmer = {
  id: "e2e-farmer-1",
  full_name: "Ravi Kumar",
  phone_number: "+919876543210",
  email: "ravi@example.com",
  role: "farmer",
  account_status: "active",
  preferred_language: "en",
};
const owner = {
  id: "e2e-owner-1",
  full_name: "Equipment Owner",
  phone_number: "+919999999999",
  email: "owner@example.com",
  role: "owner",
  account_status: "active",
  preferred_language: "en",
};

function createBookingBackend(page, kind) {
  const state = {
    booking: null,
    farmerConsent: false,
    ownerConsent: false,
    contactViews: 0,
    completed: false,
    listing: kind === "equipment"
      ? {
          id: "e2e-equipment-1", category: "tractor", title: "45 HP Tractor",
          description: "Tractor for field preparation", price_amount: "1200.00",
          price_unit: "acre", condition: "good", service_village: "Bapatla",
          service_mandal: "Bapatla", service_district: "Bapatla",
          service_state: "Andhra Pradesh", status: "active",
        }
      : {
          id: "e2e-transport-1", vehicle_type: "pickup", title: "Farm Pickup",
          description: "Pickup for produce transport", price_amount: "2500.00",
          price_unit: "trip", load_capacity_kg: 2500,
          service_village: "Bapatla", service_mandal: "Bapatla",
          service_district: "Bapatla", service_state: "Andhra Pradesh",
          registration_status: "submitted", insurance_status: "submitted",
          status: "active",
        },
  };
  const base = kind === "equipment" ? "/marketplace" : "/transport";
  const bookingId = kind === "equipment" ? "e2e-equipment-booking" : "e2e-transport-booking";
  const profileFor = (token) => token === "owner-access" ? owner : farmer;
  const bookingResponse = () => ({
    id: bookingId,
    listing_id: state.listing.id,
    farmer_id: farmer.id,
    owner_id: owner.id,
    listing_title: state.listing.title,
    status: state.completed ? "completed" : state.booking?.status || "requested",
    start_date: "2027-01-10",
    end_date: "2027-01-10",
    pickup_date: "2027-01-10",
    farmer_contact_consent: state.farmerConsent,
    owner_contact_consent: state.ownerConsent,
    ...(kind === "transport" ? {
      pickup_village: "Bapatla", pickup_district: "Bapatla",
      destination_village: "Guntur", destination_district: "Guntur",
      load_weight_kg: 1200, estimated_charge: "3000.00",
    } : {}),
  });

  page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const url = new URL(req.url());
    const path = url.pathname.replace("/api/v1", "");
    const method = req.method();
    const token = (req.headers()["authorization"] || "").replace("Bearer ", "");
    const currentUser = profileFor(token);
    const json = async (body, status = 200) => route.fulfill({
      status, contentType: "application/json", body: JSON.stringify(body),
    });

    if (path === "/auth/me" && method === "GET") return json(currentUser);
    if (path === "/farmer/plots" && method === "GET") return json([]);
    if (path === `${base}/listings` && method === "GET") {
      return json(currentUser.role === "farmer" ? [state.listing] : []);
    }
    if (path === `${base}/listings/mine` && method === "GET") {
      return json(currentUser.role === "owner" ? [state.listing] : []);
    }
    if (path === `${base}/bookings/mine` && method === "GET") {
      return json(state.booking ? [bookingResponse()] : []);
    }
    if (path === `${base}/listings/${state.listing.id}/bookings` && method === "POST") {
      state.booking = { status: "requested" };
      return json(bookingResponse(), 201);
    }
    if (path === `${base}/bookings/${bookingId}/decision` && method === "POST") {
      state.booking.status = req.postDataJSON().decision === "accept" ? "accepted" : "rejected";
      return json(bookingResponse());
    }
    if (path === `${base}/bookings/${bookingId}/contact-consent` && method === "PUT") {
      if (currentUser.id === farmer.id) state.farmerConsent = req.postDataJSON().share_contact;
      if (currentUser.id === owner.id) state.ownerConsent = req.postDataJSON().share_contact;
      return json({
        own_consent: currentUser.id === farmer.id ? state.farmerConsent : state.ownerConsent,
        other_party_consent: currentUser.id === farmer.id ? state.ownerConsent : state.farmerConsent,
        contact_details_available: state.farmerConsent && state.ownerConsent,
      });
    }
    if (path === `${base}/bookings/${bookingId}/contact-details` && method === "GET") {
      if (!state.farmerConsent || !state.ownerConsent || state.booking?.status !== "accepted") {
        return json({ detail: "Both parties must agree." }, 403);
      }
      state.contactViews += 1;
      return json({
        farmer: { full_name: farmer.full_name, phone_number: farmer.phone_number },
        owner: { full_name: owner.full_name, phone_number: owner.phone_number },
      });
    }
    if (path === `${base}/bookings/${bookingId}/complete` && method === "POST") {
      state.completed = true;
      return json(bookingResponse());
    }
    return json({ detail: `Unexpected ${method} ${path}` }, 500);
  });

  return state;
}

async function signInAs(page, role) {
  await page.evaluate((token) => {
    sessionStorage.setItem("sa_access_token", token);
    sessionStorage.setItem("sa_refresh_token", "e2e-refresh");
    sessionStorage.setItem("sa_language", "en");
  }, role === "owner" ? "owner-access" : "farmer-access");
  await page.reload();
}

async function openMarketplace(page) {
  await page.getByRole("button", { name: "Equipment marketplace", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Equipment listings" })).toBeVisible();
}

async function openTransport(page, role = "farmer") {
  await page.getByRole("button", { name: "Transport services" }).click();
  await expect(page.getByRole("heading", {
    name: role === "owner" ? "Transport listings" : "Vehicles",
  })).toBeVisible();
}

test("equipment booking: farmer request, owner acceptance, mutual consent, withdrawal and completion", async ({ page }) => {
  const state = createBookingBackend(page, "equipment");
  await page.addInitScript(() => {
    if (!sessionStorage.getItem("sa_access_token")) {
      sessionStorage.setItem("sa_access_token", "farmer-access");
      sessionStorage.setItem("sa_refresh_token", "e2e-refresh");
    }
    sessionStorage.setItem("sa_language", "en");
  });
  await page.goto("/");
  await openMarketplace(page);

  await expect(page.getByRole("heading", { name: "45 HP Tractor" })).toBeVisible();
  await page.getByText("Request this equipment").click();
  const requestForm = page.locator(".booking-form");
  await requestForm.getByLabel("From").fill("2027-01-10");
  await requestForm.getByLabel("To").fill("2027-01-10");
  await requestForm.getByRole("button", { name: "Send booking request" }).click();
  await expect(page.getByText("requested", { exact: true })).toBeVisible();

  await signInAs(page, "owner");
  await expect(page.getByRole("heading", { name: "Booking requests" })).toBeVisible();
  await page.getByRole("button", { name: "Accept", exact: true }).click();
  await expect(page.getByText("accepted", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Agree to share my phone" }).click();
  await expect(page.getByText(/The other party has not agreed yet/)).toBeVisible();

  await signInAs(page, "farmer");
  await openMarketplace(page);
  await page.getByRole("button", { name: "Agree to share my phone" }).click();
  await expect(page.getByRole("button", { name: "View contact details" })).toBeVisible();
  await page.getByRole("button", { name: "View contact details" }).click();
  await expect(page.getByText(/\+919999999999/)).toBeVisible();
  await expect(page.getByText("+919876543210", { exact: true })).toBeVisible();
  expect(state.contactViews).toBe(1);

  await signInAs(page, "owner");
  await page.getByRole("button", { name: "Withdraw contact consent" }).click();
  await expect(page.getByText(/You have not agreed to share your phone number/)).toBeVisible();
  await expect(page.getByRole("button", { name: "View contact details" })).toHaveCount(0);
  await page.getByRole("button", { name: "Mark completed" }).click();
  await expect(page.getByText("completed", { exact: true })).toBeVisible();

  await signInAs(page, "farmer");
  await openMarketplace(page);
  await expect(page.getByText("completed", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "View contact details" })).toHaveCount(0);
});

test("transport booking: farmer request, owner acceptance and contact release after both consents", async ({ page }) => {
  const state = createBookingBackend(page, "transport");
  await page.addInitScript(() => {
    if (!sessionStorage.getItem("sa_access_token")) {
      sessionStorage.setItem("sa_access_token", "farmer-access");
      sessionStorage.setItem("sa_refresh_token", "e2e-refresh");
    }
    sessionStorage.setItem("sa_language", "en");
  });
  await page.goto("/");
  await openMarketplace(page);
  await openTransport(page);

  await expect(page.getByRole("heading", { name: "Farm Pickup" })).toBeVisible();
  await page.getByText("Request transport", { exact: true }).click();
  const form = page.locator(".transport-booking-form");
  await form.getByLabel("Pickup date").fill("2027-01-12");
  await form.getByLabel("Village").nth(0).fill("Bapatla");
  await form.getByLabel("Mandal / Taluk").nth(0).fill("Bapatla");
  await form.getByLabel("District").nth(0).fill("Bapatla");
  await form.getByLabel("State").nth(0).fill("Andhra Pradesh");
  await form.getByLabel("Village").nth(1).fill("Guntur");
  await form.getByLabel("Mandal / Taluk").nth(1).fill("Guntur");
  await form.getByLabel("District").nth(1).fill("Guntur");
  await form.getByLabel("State").nth(1).fill("Andhra Pradesh");
  await form.getByLabel("What are you transporting?").fill("Paddy bags");
  await form.getByLabel("Estimated load (kg)").fill("1200");
  await form.getByRole("button", { name: "Send transport request" }).click();
  await expect(page.getByText("requested", { exact: true })).toBeVisible();

  await signInAs(page, "owner");
  await openTransport(page, "owner");
  await expect(page.getByRole("heading", { name: "Transport bookings" })).toBeVisible();
  await page.getByRole("button", { name: "Accept", exact: true }).click();
  await expect(page.getByText("accepted", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Agree to share my phone" }).click();

  await signInAs(page, "farmer");
  await openMarketplace(page);
  await openTransport(page);
  await page.getByRole("button", { name: "Agree to share my phone" }).click();
  await page.getByRole("button", { name: "View contact details" }).click();
  await expect(page.getByText(/\+919999999999/)).toBeVisible();
  await expect(page.getByText("+919876543210", { exact: true })).toBeVisible();
  expect(state.contactViews).toBe(1);
});
