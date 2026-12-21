import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import App from "./App.jsx";
import { LanguageProvider } from "./i18n.jsx";

const farmerSession = {
  access_token: "test-access-token",
  refresh_token: "test-refresh-token",
  expires_in: 900,
  user: {
    id: "farmer-1",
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
  id: "plot-1",
  soil_type: "red",
  water_source: "borewell",
  village: "Chinna Ganjam",
  mandal: "Chirala",
  district: "Bapatla",
  state: "Andhra Pradesh",
};

const savedCrop = {
  id: "crop-cycle-1",
  crop_name: "Paddy",
  variety: null,
  season: "kharif",
  cultivation_date: "2026-12-01",
  expected_harvest_date: null,
};

function jsonResponse(data, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => data,
  };
}

describe("farmer first-use journey", () => {
  beforeEach(() => {
    sessionStorage.clear();
    sessionStorage.setItem("sa_language", "en");
    vi.stubGlobal("fetch", vi.fn(async (url, options = {}) => {
      const method = options.method || "GET";
      if (url.endsWith("/auth/register") && method === "POST") {
        return jsonResponse(farmerSession, 201);
      }
      if (url.endsWith("/auth/phone-verification/request") && method === "POST") {
        return jsonResponse({ challenge_id: "11111111-1111-4111-8111-111111111111", expires_in_seconds: 300, resend_after_seconds: 60 });
      }
      if (url.endsWith("/auth/phone-verification/verify") && method === "POST") {
        return jsonResponse({ verified: true, message: "Phone number verified successfully." });
      }
      if (url.endsWith("/farmer/plots") && method === "GET") {
        return jsonResponse([]);
      }
      if (url.endsWith("/farmer/plots") && method === "POST") {
        return jsonResponse(savedPlot, 201);
      }
      if (url.endsWith("/farmer/plots/plot-1/crop-cycles") && method === "POST") {
        return jsonResponse(savedCrop, 201);
      }
      throw new Error(`Unexpected API request: ${method} ${url}`);
    }));
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it("lets a signed-in farmer request and submit a phone verification code", async () => {
    const user = userEvent.setup();
    render(
      <LanguageProvider>
        <App />
      </LanguageProvider>,
    );

    await user.type(screen.getByLabelText("Full name"), "Ravi Kumar");
    await user.type(screen.getByLabelText("Mobile number"), "+919876543210");
    await user.type(screen.getByLabelText("Password"), "StrongPass123!");
    await user.click(screen.getByRole("checkbox", {
      name: "I agree to the terms and privacy notice.",
    }));
    await user.click(screen.getByRole("button", { name: "Create farmer account" }));

    await user.click(await screen.findByRole("button", { name: "Send verification code" }));
    const codeInput = await screen.findByLabelText("Six-digit verification code");
    await user.type(codeInput, "123456");
    await user.click(screen.getByRole("button", { name: "Verify phone number" }));

    expect(await screen.findByRole("heading", { name: "Phone number verified" })).toBeInTheDocument();
    expect(fetch.mock.calls.some(([url, options]) =>
      url.endsWith("/auth/phone-verification/verify") &&
      options?.method === "POST" &&
      JSON.parse(options.body).code === "123456"
    )).toBe(true);
  });

  it("registers a farmer, saves farm details, then records the selected crop", async () => {
    const user = userEvent.setup();
    render(
      <LanguageProvider>
        <App />
      </LanguageProvider>,
    );

    await user.type(screen.getByLabelText("Full name"), "Ravi Kumar");
    await user.type(screen.getByLabelText("Mobile number"), "+919876543210");
    await user.type(screen.getByLabelText("Password"), "StrongPass123!");
    await user.click(screen.getByRole("checkbox", {
      name: "I agree to the terms and privacy notice.",
    }));
    await user.click(screen.getByRole("button", { name: "Create farmer account" }));

    expect(await screen.findByText("Tell us about your farm")).toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText("What type of soil do you have?"), "red");
    await user.selectOptions(screen.getByLabelText("What is your water source?"), "borewell");
    await user.type(screen.getByLabelText("Village"), "Chinna Ganjam");
    await user.type(screen.getByLabelText("Mandal / Taluk"), "Chirala");
    await user.type(screen.getByLabelText("District"), "Bapatla");
    await user.type(screen.getByLabelText("State"), "Andhra Pradesh");
    await user.click(screen.getByRole("button", { name: "Save farm details" }));

    expect(await screen.findByRole("heading", { name: "Which crop are you growing?" })).toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText("Crop"), "Paddy");
    await user.selectOptions(screen.getByLabelText("Growing season"), "kharif");
    await user.clear(screen.getByLabelText("Cultivation date"));
    await user.type(screen.getByLabelText("Cultivation date"), "2026-12-01");
    await user.click(screen.getByRole("button", { name: "Start crop progress" }));

    expect(await screen.findByText("Paddy")).toBeInTheDocument();
    expect(screen.getByText("Crop progress")).toBeInTheDocument();

    await waitFor(() => {
      const requests = fetch.mock.calls;
      expect(requests.some(([url, options]) =>
        url.endsWith("/farmer/plots") && options?.method === "POST"
      )).toBe(true);
      expect(requests.some(([url, options]) =>
        url.endsWith("/farmer/plots/plot-1/crop-cycles") && options?.method === "POST"
      )).toBe(true);
    });
  });

  it("lets a user request a password reset and set a new password with an SMS code", async () => {
    fetch.mockImplementation(async (url, options = {}) => {
      if (url.endsWith("/auth/password-reset/request") && options.method === "POST") {
        return jsonResponse({ message: "If an account with a verified phone number exists, a reset code will be sent." }, 202);
      }
      if (url.endsWith("/auth/password-reset/confirm") && options.method === "POST") {
        return jsonResponse({ message: "Password updated. Sign in again with your new password." });
      }
      throw new Error(`Unexpected API request: ${options.method || "GET"} ${url}`);
    });

    const user = userEvent.setup();
    render(
      <LanguageProvider>
        <App />
      </LanguageProvider>,
    );

    await user.click(screen.getByRole("button", { name: "Sign in" }));
    await user.click(screen.getByRole("button", { name: "Forgot password?" }));
    await user.type(screen.getByLabelText("Mobile number"), "+919876543210");
    await user.click(screen.getByRole("button", { name: "Send reset code" }));

    expect(await screen.findByText("Enter the six-digit code sent to your verified mobile number and choose a new password.")).toBeInTheDocument();
    await user.type(screen.getByLabelText("Six-digit reset code"), "654321");
    await user.type(screen.getByLabelText("New password"), "NewStrongPass456!");
    await user.click(screen.getByRole("button", { name: "Reset password" }));

    expect(await screen.findByText("Password updated. Sign in again with your new password.")).toBeInTheDocument();
    expect(fetch.mock.calls.some(([url, options]) =>
      url.endsWith("/auth/password-reset/request") &&
      JSON.parse(options.body).phone_number === "+919876543210"
    )).toBe(true);
    expect(fetch.mock.calls.some(([url, options]) =>
      url.endsWith("/auth/password-reset/confirm") &&
      JSON.parse(options.body).code === "654321" &&
      JSON.parse(options.body).new_password === "NewStrongPass456!"
    )).toBe(true);
  });

});