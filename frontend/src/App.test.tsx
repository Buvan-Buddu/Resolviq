import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import App from "./App";

describe("App foundation", () => {
  it("renders the ResolvIQ platform foundation shell", () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({
          status: "ok",
          service: "ResolvIQ",
          version: "0.1.0",
          environment: "development",
          timestamp: new Date().toISOString(),
          dependencies: { database: "connected", redis: "connected" },
        }),
      }),
    );

    render(<App />);

    expect(screen.getByText("Platform Foundation")).toBeInTheDocument();
    expect(screen.getByText("API & Infrastructure Health")).toBeInTheDocument();
  });
});
