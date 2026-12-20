import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { LanguageProvider } from "./i18n.jsx";
import TransportMarketplace from "./TransportMarketplace.jsx";

describe("transport booking contact sharing", () => {
  afterEach(() => {
    cleanup();
    sessionStorage.clear();
  });

  it("shows contact details only after both booking parties consent", async () => {
    sessionStorage.setItem("sa_language", "en");
    let farmerConsent = false;
    let ownerConsent = false;
    const booking = {
      id: "transport-booking-123",
      listing_id: "vehicle-1",
      farmer_id: "farmer-1",
      owner_id: "owner-1",
      pickup_date: "2027-01-12",
      pickup_village: "Bapatla",
      pickup_district: "Bapatla",
      destination_village: "Guntur",
      destination_district: "Guntur",
      load_weight_kg: 1200,
      estimated_charge: "3000.00",
      status: "accepted",
      listing_title: "Pickup",
      farmer_contact_consent: false,
      owner_contact_consent: false,
    };
    const request = vi.fn(async (path, options = {}) => {
      if (path === "/transport/listings") return [];
      if (path === "/transport/bookings/mine") {
        return [{
          ...booking,
          farmer_contact_consent: farmerConsent,
          owner_contact_consent: ownerConsent,
        }];
      }
      if (path === "/transport/bookings/transport-booking-123/contact-consent") {
        farmerConsent = options.body.share_contact;
        return {
          own_consent: farmerConsent,
          other_party_consent: ownerConsent,
          contact_details_available: farmerConsent && ownerConsent,
        };
      }
      if (path === "/transport/bookings/transport-booking-123/contact-details") {
        if (!farmerConsent || !ownerConsent) throw new Error("Both parties must agree.");
        return {
          farmer: { full_name: "Ravi Kumar", phone_number: "+919876543210" },
          owner: { full_name: "Vehicle Owner", phone_number: "+919999999999" },
        };
      }
      throw new Error("Unexpected request: " + path);
    });

    render(
      <LanguageProvider>
        <TransportMarketplace
          user={{ id: "farmer-1", role: "farmer", full_name: "Ravi Kumar" }}
          request={request}
          onBack={() => {}}
          onLogout={() => {}}
          onSwitchEquipment={() => {}}
        />
      </LanguageProvider>,
    );

    await screen.findByText("Pickup");
    expect(screen.queryByRole("button", { name: "View contact details" })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Agree to share my phone" }));
    await waitFor(() => {
      expect(request).toHaveBeenCalledWith(
        "/transport/bookings/transport-booking-123/contact-consent",
        { method: "PUT", body: { share_contact: true } },
      );
    });
    expect(screen.queryByRole("button", { name: "View contact details" })).not.toBeInTheDocument();

    ownerConsent = true;
    fireEvent.click(screen.getByRole("button", { name: "Agree to share my phone" }));
    await waitFor(() => {
      expect(screen.getByRole("button", { name: "View contact details" })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "View contact details" }));
    expect(await screen.findByText("+919999999999")).toBeInTheDocument();
    expect(screen.getByText("+919876543210")).toBeInTheDocument();
  });
});
