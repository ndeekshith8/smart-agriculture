import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import AdminWorkspace from "./AdminWorkspace.jsx";
import { LanguageProvider } from "./i18n.jsx";


describe("AdminWorkspace audit activity", () => {
  it("loads and displays recent audit events for the administrator", async () => {
    const request = vi.fn(async (path) => {
      if (path === "/admin/audit-logs?limit=50") {
        return [{
          id: "audit-event-1",
          actor_role: "admin",
          action: "auth.login_succeeded",
          resource_type: "user",
          resource_id: "user-123",
          details: { new_status: "active" },
          created_at: "2026-12-20T10:00:00Z",
        }];
      }
      return [];
    });

    render(
      <LanguageProvider>
        <AdminWorkspace
          user={{ full_name: "Platform Admin" }}
          request={request}
          onLogout={vi.fn()}
        />
      </LanguageProvider>,
    );

    expect(await screen.findByText("auth.login.succeeded")).toBeInTheDocument();
    expect(screen.getByText("user · user-123")).toBeInTheDocument();
    expect(screen.getByText("new status: active")).toBeInTheDocument();
    expect(request).toHaveBeenCalledWith("/admin/audit-logs?limit=50");
  });
});
