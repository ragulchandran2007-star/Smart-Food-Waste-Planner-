import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { AssumptionsBadge } from "./components/AssumptionsBadge";
import { UncertaintyBar } from "./components/ui";
import { TodayPrepSheetPage } from "./pages/TodayPrepSheetPage";
import { ToastProvider } from "./components/ToastContext";
import { getNextServiceDate } from "./services/api";

const MOCK_PLANS = [
  {
    id: 1,
    plan_date: "2026-12-15",
    meal_slot: "Lunch",
    item_id: 4,
    item_name: "Chicken Biryani",
    item_code: "ITEM-004",
    perishability: "High",
    shelf_life_hours: 4,
    max_prep_capacity: 180,
    policy_name: "Balanced",
    shortage_penalty_used: 25,
    predicted_demand: 132.5,
    lower_bound: 118.0,
    upper_bound: 149.0,
    recommended_qty: 138,
    final_qty: 138,
    is_overridden: false,
    expected_leftover: 8.2,
    expected_shortage: 2.7,
    expected_waste_cost: 639.6,
    expected_lost_sales_cost: 243.0,
    expected_total_cost: 882.6,
    explanation: "Policy=Balanced | Prepare in two batches (69 + 69 units) due to 4h shelf life.",
    censoring_warning: true,
    censoring_note: "Stock-out censoring alert: 44% of historical days sold out early.",
  },
];

describe("Smart Canteen Frontend Components & Pages", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string) => {
        if (url.includes("/planner/plans")) {
          return Promise.resolve({ ok: true, json: () => Promise.resolve(MOCK_PLANS) } as Response);
        }
        if (url.includes("/daily-records")) {
          return Promise.resolve({ ok: true, json: () => Promise.resolve({ items: [], total: 0, page: 1, page_size: 14 }) } as Response);
        }
        return Promise.resolve({ ok: true, json: () => Promise.resolve({}) } as Response);
      })
    );
  });

  it("renders AssumptionsBadge with NFR-02 disclosures", () => {
    render(<AssumptionsBadge shortagePenalty={30} disposalCost={4} horizonDays={30} />);
    expect(screen.getByText(/Assumptions \(NFR-02\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Shortage Penalty ₹30\/unit/i)).toBeInTheDocument();
  });

  it("renders UncertaintyBar with lower, point, and upper bounds", () => {
    render(<UncertaintyBar lower={100} point={120} upper={140} recommended={125} maxCap={180} />);
    expect(screen.getByText("100")).toBeInTheDocument();
    expect(screen.getByText("Est 120")).toBeInTheDocument();
    expect(screen.getByText("140")).toBeInTheDocument();
  });

  it("renders TodayPrepSheetPage, supports one-tap Accept and ExplainDrawer", async () => {
    render(
      <MemoryRouter>
        <ToastProvider>
          <TodayPrepSheetPage />
        </ToastProvider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("Chicken Biryani")).toBeInTheDocument();
    });

    expect(screen.getAllByText("138").length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText(/Censoring Alert/i)).toBeInTheDocument();
    expect(screen.getByText(/Prepare in 2 Batches/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Accept/i }));
    expect(screen.getByRole("button", { name: /Accepted/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Explain/i }));
    await waitFor(() => {
      expect(screen.getByText(/Why 138 units\?/i)).toBeInTheDocument();
    });
  });

  it("formats getNextServiceDate using local calendar date instead of UTC", () => {
    vi.useFakeTimers();
    try {
      // 2026-12-14 01:00 local time (still Dec 14 locally; before 10am -> today)
      vi.setSystemTime(new Date(2026, 11, 14, 1, 0, 0));
      expect(getNextServiceDate()).toBe("2026-12-14");
      // 2026-12-14 23:30 local time (after 10am -> tomorrow Dec 15)
      vi.setSystemTime(new Date(2026, 11, 14, 23, 30, 0));
      expect(getNextServiceDate()).toBe("2026-12-15");
    } finally {
      vi.useRealTimers();
    }
  });
});
