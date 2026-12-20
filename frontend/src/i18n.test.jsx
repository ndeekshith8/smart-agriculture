import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { LanguageProvider, LanguageSwitcher, useLanguage } from "./i18n.jsx";

function LanguageProbe() {
  const { language, t } = useLanguage();
  return (
    <div>
      <output data-testid="language">{language}</output>
      <p>{t("auth.title")}</p>
      <p data-testid="missing">{t("not.a.real.translation")}</p>
    </div>
  );
}

describe("language preferences", () => {
  beforeEach(() => {
    sessionStorage.clear();
    document.documentElement.lang = "";
  });

  afterEach(() => cleanup());

  it("starts in Telugu when no saved preference exists", () => {
    render(
      <LanguageProvider>
        <LanguageProbe />
      </LanguageProvider>,
    );

    expect(screen.getByTestId("language")).toHaveTextContent("te");
    expect(document.documentElement.lang).toBe("te");
  });

  it("restores a supported saved language", () => {
    sessionStorage.setItem("sa_language", "hi");

    render(
      <LanguageProvider>
        <LanguageProbe />
      </LanguageProvider>,
    );

    expect(screen.getByTestId("language")).toHaveTextContent("hi");
    expect(document.documentElement.lang).toBe("hi");
  });

  it("switches language and persists the selection", () => {
    render(
      <LanguageProvider>
        <>
          <LanguageSwitcher />
          <LanguageProbe />
        </>
      </LanguageProvider>,
    );

    fireEvent.change(screen.getByRole("combobox", { name: "భాష" }), {
      target: { value: "en" },
    });

    expect(screen.getByTestId("language")).toHaveTextContent("en");
    expect(screen.getByText("Plan your crop, one step at a time.")).toBeInTheDocument();
    expect(sessionStorage.getItem("sa_language")).toBe("en");
    expect(document.documentElement.lang).toBe("en");
  });

  it("restores the previous language when saving a preference fails", async () => {
    render(
      <LanguageProvider>
        <LanguageSwitcher onChange={() => Promise.reject(new Error("offline"))} />
        <LanguageProbe />
      </LanguageProvider>,
    );

    fireEvent.change(screen.getByRole("combobox", { name: "భాష" }), {
      target: { value: "en" },
    });

    await waitFor(() => {
      expect(screen.getByTestId("language")).toHaveTextContent("te");
    });
    expect(screen.getByRole("alert")).toHaveTextContent("Could not save language");
    expect(sessionStorage.getItem("sa_language")).toBe("te");
  });

  it("falls back to English for missing translations and returns unknown keys", () => {
    render(
      <LanguageProvider>
        <LanguageProbe />
      </LanguageProvider>,
    );

    expect(screen.getByText("Plan your crop, one step at a time.")).toBeInTheDocument();
    expect(screen.getByTestId("missing")).toHaveTextContent("not.a.real.translation");
  });

  it("ignores unsupported saved language values", () => {
    sessionStorage.setItem("sa_language", "fr");

    render(
      <LanguageProvider>
        <LanguageProbe />
      </LanguageProvider>,
    );

    expect(screen.getByTestId("language")).toHaveTextContent("te");
  });
});
