export type AnyRecord = Record<string, any>;

export interface BootstrapResult {
  onboardingRequired: boolean;
  workspace?: AnyRecord | null;
  businessEntity?: AnyRecord | null;
  user?: AnyRecord | null;
  dashboard?: DashboardSummary | null;
}

export interface DashboardSummary {
  totalSales: string | number;
  collectionsReceived: string | number;
  outstandingReceivables: string | number;
  totalExpenses: string | number;
  pendingSyncItems: number;
  gst?: {
    output_gst: string;
    input_gst: string;
    gst_paid: string;
    balance_gst_payable: string;
  } | null;
}

export interface AppData {
  businessEntities: AnyRecord[];
  clients: AnyRecord[];
  vendors: AnyRecord[];
  items: AnyRecord[];
  invoices: AnyRecord[];
  taxRates: AnyRecord[];
  dashboard: DashboardSummary | null;
}

export type ViewKey =
  | "dashboard"
  | "new-invoice"
  | "invoices"
  | "clients"
  | "vendors"
  | "items"
  | "settings";
