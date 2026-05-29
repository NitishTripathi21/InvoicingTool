import type { AnyRecord, BootstrapResult } from "../types";

const state = {
  bootstrapped: false,
  user: null as AnyRecord | null,
  workspace: null as AnyRecord | null,
  businessEntity: null as AnyRecord | null,
  clients: [] as AnyRecord[],
  vendors: [] as AnyRecord[],
  items: [] as AnyRecord[],
  taxRates: [] as AnyRecord[],
  invoices: [] as AnyRecord[],
  invoiceLines: new Map<string, AnyRecord[]>(),
  invoiceSnapshots: new Map<string, AnyRecord[]>()
};

let nextInvoiceNumber = 1;

export async function demoCommand<T>(command: string, payload: AnyRecord): Promise<T> {
  switch (command) {
    case "bootstrap":
      return bootstrap() as T;
    case "complete_onboarding":
      return completeOnboarding(payload) as T;
    case "list_business_entities":
      return { businessEntities: state.businessEntity ? [state.businessEntity] : [] } as T;
    case "list_clients":
      return { clients: state.clients } as T;
    case "list_vendors":
      return { vendors: state.vendors } as T;
    case "list_items":
      return { items: state.items } as T;
    case "list_tax_rates":
      return { taxRates: state.taxRates } as T;
    case "list_invoices":
      return { invoices: state.invoices } as T;
    case "create_client":
      return createClient(payload) as T;
    case "create_vendor":
      return createVendor(payload) as T;
    case "create_item":
      return createItem(payload) as T;
    case "create_invoice":
      return createInvoice(payload) as T;
    case "get_invoice":
      return getInvoice(payload.invoiceId) as T;
    case "dashboard":
      return { dashboard: dashboard() } as T;
    case "search":
      return { results: search(payload.query || "") } as T;
    default:
      throw new Error(`Demo API does not implement ${command}`);
  }
}

function bootstrap(): BootstrapResult {
  if (!state.bootstrapped) {
    return { onboardingRequired: true };
  }
  return {
    onboardingRequired: false,
    workspace: state.workspace,
    businessEntity: state.businessEntity,
    user: state.user,
    dashboard: dashboard()
  };
}

function completeOnboarding(payload: AnyRecord) {
  state.bootstrapped = true;
  state.user = {
    id: "demo_user",
    name: payload.user?.name || "Owner",
    email: payload.user?.email || "owner@example.local"
  };
  state.workspace = {
    id: "demo_workspace",
    name: payload.workspace?.name || "Demo Workspace",
    default_currency: "INR",
    country: "India"
  };
  state.businessEntity = {
    id: "demo_entity",
    legal_name: payload.businessEntity?.legalName || "Demo Business",
    trade_name: payload.businessEntity?.tradeName || "",
    gstin: payload.businessEntity?.gstin || "",
    pan: payload.businessEntity?.pan || "",
    state_code: payload.businessEntity?.stateCode || payload.address?.stateCode || "27",
    email: payload.businessEntity?.email || "",
    phone: payload.businessEntity?.phone || ""
  };
  state.taxRates = [
    taxRate("tax_0", "GST 0%", 0, 0, 0, 0),
    taxRate("tax_5", "GST 5%", 5, 2.5, 2.5, 5),
    taxRate("tax_12", "GST 12%", 12, 6, 6, 12),
    taxRate("tax_18", "GST 18%", 18, 9, 9, 18),
    taxRate("tax_28", "GST 28%", 28, 14, 14, 28)
  ];
  return {
    workspaceId: state.workspace.id,
    userId: state.user.id,
    businessEntityId: state.businessEntity.id
  };
}

function createClient(payload: AnyRecord) {
  const client = {
    id: `client_${Date.now()}`,
    legal_name: payload.legalName,
    display_name: payload.displayName || payload.legalName,
    gstin: payload.gstin || "",
    pan: payload.pan || "",
    state_code: payload.stateCode || "",
    status: "Active"
  };
  state.clients.unshift(client);
  return { partyId: client.id };
}

function createVendor(payload: AnyRecord) {
  const vendor = {
    id: payload.partyId || `vendor_${Date.now()}`,
    legal_name: payload.legalName,
    display_name: payload.displayName || payload.legalName,
    gstin: payload.gstin || "",
    state_code: payload.stateCode || "",
    status: "Active"
  };
  state.vendors.unshift(vendor);
  return { partyId: vendor.id };
}

function createItem(payload: AnyRecord) {
  const item = {
    id: `item_${Date.now()}`,
    name: payload.name,
    item_type: payload.itemType || "Service",
    description: payload.description || payload.name,
    hsn_sac: payload.hsnSac || "",
    default_unit: payload.defaultUnit || "Project",
    default_rate: Number(payload.defaultRate || 0),
    default_tax_rate_id: payload.defaultTaxRateId || "tax_18",
    tax_rate_name: state.taxRates.find((rate) => rate.id === (payload.defaultTaxRateId || "tax_18"))?.rate_name
  };
  state.items.unshift(item);
  return { itemId: item.id };
}

function createInvoice(payload: AnyRecord) {
  const client = state.clients.find((item) => item.id === payload.billToPartyId);
  const lines = (payload.lineItems || []).map((line: AnyRecord, index: number) => {
    const item = state.items.find((candidate) => candidate.id === line.itemId);
    const rate = Number(line.rate || item?.default_rate || 0);
    const showQuantity = line.showQuantity !== false;
    const quantity = showQuantity ? Number(line.quantity || 1) : 1;
    const taxRate = state.taxRates.find((candidate) => candidate.id === (line.gstRateId || item?.default_tax_rate_id));
    const taxable = rate * quantity;
    const igst = taxable * Number(taxRate?.igst_rate || 0) / 100;
    return {
      id: `line_${Date.now()}_${index}`,
      description: line.description || item?.description || item?.name || "",
      hsn_sac: line.hsnSac || item?.hsn_sac || "",
      quantity,
      show_quantity: showQuantity ? 1 : 0,
      unit: line.unit || item?.default_unit || "",
      rate,
      taxable_value: taxable,
      igst_amount: igst,
      line_total: taxable + igst,
      sort_order: index + 1
    };
  });
  const taxable = lines.reduce((sum: number, line: AnyRecord) => sum + Number(line.taxable_value), 0);
  const igst = lines.reduce((sum: number, line: AnyRecord) => sum + Number(line.igst_amount), 0);
  const grandTotal = taxable + igst;
  const invoiceNo = `C360/2026-27/${String(nextInvoiceNumber++).padStart(4, "0")}`;
  const invoice = {
    id: `invoice_${Date.now()}`,
    invoice_no: invoiceNo,
    invoice_date: payload.invoiceDate,
    due_date: payload.dueDate || "",
    client_name: client?.legal_name || "Client",
    bill_to_party_id: payload.billToPartyId,
    business_entity_id: payload.businessEntityId,
    taxable_total: taxable,
    total_tax: igst,
    igst_total: igst,
    grand_total: grandTotal,
    amount_received: 0,
    balance_due: grandTotal,
    status: "Generated",
    payment_status: "Unpaid",
    sync_status: "PendingCreate"
  };
  state.invoices.unshift(invoice);
  state.invoiceLines.set(invoice.id, lines);
  state.invoiceSnapshots.set(invoice.id, [
    { snapshot_type: "BillFrom", legal_name: state.businessEntity?.legal_name, gstin: state.businessEntity?.gstin },
    { snapshot_type: "BillTo", legal_name: client?.legal_name, gstin: client?.gstin }
  ]);
  return { invoiceId: invoice.id, invoice: getInvoice(invoice.id).invoice };
}

function getInvoice(invoiceId: string) {
  const invoice = state.invoices.find((item) => item.id === invoiceId);
  if (!invoice) {
    throw new Error("Invoice not found");
  }
  return {
    invoice: {
      invoice,
      lineItems: state.invoiceLines.get(invoiceId) || [],
      partySnapshots: state.invoiceSnapshots.get(invoiceId) || [],
      taxSnapshots: [],
      bankSnapshot: null
    }
  };
}

function dashboard() {
  const totalSales = state.invoices.reduce((sum, invoice) => sum + Number(invoice.grand_total || 0), 0);
  const collectionsReceived = state.invoices.reduce((sum, invoice) => sum + Number(invoice.amount_received || 0), 0);
  const outstandingReceivables = state.invoices.reduce((sum, invoice) => sum + Number(invoice.balance_due || 0), 0);
  return {
    totalSales,
    collectionsReceived,
    outstandingReceivables,
    totalExpenses: 0,
    pendingSyncItems: state.invoices.length + state.clients.length + state.items.length,
    gst: {
      output_gst: String(state.invoices.reduce((sum, invoice) => sum + Number(invoice.total_tax || 0), 0)),
      input_gst: "0",
      gst_paid: "0",
      balance_gst_payable: String(state.invoices.reduce((sum, invoice) => sum + Number(invoice.total_tax || 0), 0))
    }
  };
}

function search(query: string) {
  const term = query.toLowerCase();
  const rows = [
    ...state.clients.map((item) => ({ object_type: "Party", object_id: item.id, title: item.legal_name, body: item.gstin })),
    ...state.items.map((item) => ({ object_type: "Item", object_id: item.id, title: item.name, body: item.description })),
    ...state.invoices.map((item) => ({ object_type: "Invoice", object_id: item.id, title: item.invoice_no, body: item.client_name }))
  ];
  return rows.filter((row) => `${row.title} ${row.body}`.toLowerCase().includes(term));
}

function taxRate(id: string, name: string, total: number, cgst: number, sgst: number, igst: number) {
  return {
    id,
    rate_name: name,
    total_rate: total,
    cgst_rate: cgst,
    sgst_rate: sgst,
    igst_rate: igst
  };
}
