import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { LanguageProvider } from "./i18n.jsx";
import Marketplace from "./Marketplace.jsx";

describe("equipment booking contact sharing", () => {
  afterEach(() => {
    cleanup();
    sessionStorage.clear();
  });

  it("requires mutual consent before showing contact details", async () => {
    sessionStorage.setItem("sa_language", "en");
    let farmerConsent = false;
    let ownerConsent = false;
    const booking = {
      id: "booking-12345678",
      listing_id: "listing-1",
      farmer_id: "farmer-1",
      owner_id: "owner-1",
      start_date: "2027-01-10",
      end_date: "2027-01-10",
      status: "accepted",
      listing_title: "Tractor",
      farmer_contact_consent: false,
      owner_contact_consent: false,
    };
    const request = vi.fn(async (path, options = {}) => {
      if (path === "/marketplace/listings") return [];
      if (path === "/marketplace/bookings/mine") {
        return [{
          ...booking,
          farmer_contact_consent: farmerConsent,
          owner_contact_consent: ownerConsent,
        }];
      }
      if (path === "/marketplace/bookings/booking-12345678/contact-consent") {
        farmerConsent = options.body.share_contact;
        return {
          own_consent: farmerConsent,
          other_party_consent: ownerConsent,
          contact_details_available: farmerConsent && ownerConsent,
        };
      }
      if (path === "/marketplace/bookings/booking-12345678/contact-details") {
        if (!farmerConsent || !ownerConsent) throw new Error("Both parties must agree.");
        return {
          farmer: { full_name: "Ravi Kumar", phone_number: "+919876543210" },
          owner: { full_name: "Equipment Owner", phone_number: "+919999999999" },
        };
      }
      throw new Error("Unexpected request: " + path);
    });

    render(
      <LanguageProvider>
        <Marketplace
          user={{ id: "farmer-1", role: "farmer", full_name: "Ravi Kumar" }}
          request={request}
          onBack={() => {}}
          onLogout={() => {}}
        />
      </LanguageProvider>,
    );

    await screen.findByText("Tractor");
    expect(screen.queryByRole("button", { name: "View contact details" })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Agree to share my phone" }));
    await waitFor(() => {
      expect(request).toHaveBeenCalledWith(
        "/marketplace/bookings/booking-12345678/contact-consent",
        { method: "PUT", body: { share_contact: true } },
      );
    });
    expect(await screen.findByText(/other party has not agreed yet/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "View contact details" })).not.toBeInTheDocument();

    ownerConsent = true;
    // A refreshed booking list reflects the other party's consent.
    fireEvent.click(screen.getByRole("button", { name: "Agree to share my phone" }));
    await waitFor(() => {
      expect(screen.getByRole("button", { name: "View contact details" })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "View contact details" }));
    expect(await screen.findByText("+919999999999")).toBeInTheDocument();
    expect(screen.getByText("+919876543210")).toBeInTheDocument();
  });
});
