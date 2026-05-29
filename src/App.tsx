import {
  Banknote,
  Building2,
  FileText,
  Gauge,
  LayoutDashboard,
  ListChecks,
  Package,
  Plus,
  RefreshCw,
  Search,
  Settings,
  Trash2,
  Users,
  WalletCards
} from "lucide-react";
import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { apiCommand } from "./lib/api";
import type { AnyRecord, AppData, BootstrapResult, ViewKey } from "./types";

const initialData: AppData = {
  businessEntities: [],
  clients: [],
  vendors: [],
  items: [],
  invoices: [],
  taxRates: [],
  dashboard: null
};

const navItems: Array<{ key: ViewKey; label: string; icon: typeof LayoutDashboard }> = [
  { key: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { key: "new-invoice", label: "New Invoice", icon: FileText },
  { key: "invoices", label: "Sales Invoices", icon: ListChecks },
  { key: "clients", label: "Clients", icon: Users },
  { key: "vendors", label: "Vendors", icon: Building2 },
  { key: "items", label: "Items", icon: Package },
  { key: "settings", label: "Settings", icon: Settings }
];

export default function App() {
  const [boot, setBoot] = useState<BootstrapResult | null>(null);
  const [data, setData] = useState<AppData>(initialData);
  const [activeView, setActiveView] = useState<ViewKey>("dashboard");
  const [selectedInvoiceId, setSelectedInvoiceId] = useState<string | null>(null);
  const [selectedInvoice, setSelectedInvoice] = useState<AnyRecord | null>(null);
  const [searchResults, setSearchResults] = useState<AnyRecord[]>([]);
  const [status, setStatus] = useState("Loading");
  const [error, setError] = useState<string | null>(null);

  const workspaceId = boot?.workspace?.id;
  const businessEntityId = boot?.businessEntity?.id;
  const userId = boot?.user?.id;

  const refreshData = useCallback(async (currentBoot = boot) => {
    if (!currentBoot || currentBoot.onboardingRequired || !currentBoot.workspace?.id) {
      return;
    }
    const payload = {
      workspaceId: currentBoot.workspace.id,
      businessEntityId: currentBoot.businessEntity?.id
    };
    const [
      businessEntities,
      clients,
      vendors,
      items,
      taxRates,
      invoices,
      dashboard
    ] = await Promise.all([
      apiCommand<{ businessEntities: AnyRecord[] }>("list_business_entities", payload),
      apiCommand<{ clients: AnyRecord[] }>("list_clients", payload),
      apiCommand<{ vendors: AnyRecord[] }>("list_vendors", payload),
      apiCommand<{ items: AnyRecord[] }>("list_items", payload),
      apiCommand<{ taxRates: AnyRecord[] }>("list_tax_rates", payload),
      apiCommand<{ invoices: AnyRecord[] }>("list_invoices", payload),
      apiCommand<{ dashboard: AppData["dashboard"] }>("dashboard", payload)
    ]);
    setData({
      businessEntities: businessEntities.businessEntities,
      clients: clients.clients,
      vendors: vendors.vendors,
      items: items.items,
      taxRates: taxRates.taxRates,
      invoices: invoices.invoices,
      dashboard: dashboard.dashboard
    });
  }, [boot]);

  const load = useCallback(async () => {
    try {
      setError(null);
      setStatus("Loading");
      const nextBoot = await apiCommand<BootstrapResult>("bootstrap");
      setBoot(nextBoot);
      if (!nextBoot.onboardingRequired) {
        await refreshData(nextBoot);
      }
      setStatus("Ready");
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setStatus("Error");
    }
  }, [refreshData]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (!selectedInvoiceId) {
      setSelectedInvoice(null);
      return;
    }
    void apiCommand<{ invoice: AnyRecord }>("get_invoice", { invoiceId: selectedInvoiceId })
      .then((result) => setSelectedInvoice(result.invoice))
      .catch((err) => setError(err instanceof Error ? err.message : String(err)));
  }, [selectedInvoiceId]);

  async function handleSearch(query: string) {
    if (!query.trim() || !workspaceId) {
      setSearchResults([]);
      return;
    }
    const result = await apiCommand<{ results: AnyRecord[] }>("search", {
      workspaceId,
      query: query.trim()
    });
    setSearchResults(result.results);
  }

  async function handleOnboarding(payload: AnyRecord) {
    await apiCommand("complete_onboarding", payload);
    await load();
  }

  if (!boot) {
    return <Splash status={status} error={error} />;
  }

  if (boot.onboardingRequired) {
    return <Onboarding onComplete={handleOnboarding} error={error} />;
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">IT</div>
          <div>
            <strong>Invoicing Tool</strong>
            <span>{boot.workspace?.name || "Workspace"}</span>
          </div>
        </div>
        <nav className="nav">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.key}
                className={activeView === item.key ? "nav-item active" : "nav-item"}
                onClick={() => setActiveView(item.key)}
                title={item.label}
              >
                <Icon size={18} />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>
        <div className="sync-panel">
          <span>Sync</span>
          <strong>{Number(data.dashboard?.pendingSyncItems || 0) > 0 ? "Pending" : "Synced"}</strong>
        </div>
      </aside>

      <main className="workspace">
        <TopBar
          businessName={boot.businessEntity?.legal_name || "Business Entity"}
          status={status}
          onSearch={handleSearch}
          onRefresh={load}
        />
        {error && <div className="error-banner">{error}</div>}
        {searchResults.length > 0 && <SearchResults results={searchResults} onClear={() => setSearchResults([])} />}

        {activeView === "dashboard" && (
          <Dashboard data={data} onNavigate={setActiveView} />
        )}
        {activeView === "new-invoice" && workspaceId && businessEntityId && (
          <NewInvoice
            workspaceId={workspaceId}
            businessEntityId={businessEntityId}
            userId={userId}
            clients={data.clients}
            items={data.items}
            taxRates={data.taxRates}
            onCreated={async (invoiceId) => {
              setSelectedInvoiceId(invoiceId);
              await refreshData();
              setActiveView("invoices");
            }}
          />
        )}
        {activeView === "invoices" && (
          <InvoiceScreen
            invoices={data.invoices}
            selectedInvoice={selectedInvoice}
            selectedInvoiceId={selectedInvoiceId}
            onSelect={setSelectedInvoiceId}
          />
        )}
        {activeView === "clients" && workspaceId && (
          <PartyScreen
            title="Clients"
            mode="client"
            rows={data.clients}
            workspaceId={workspaceId}
            userId={userId}
            onRefresh={refreshData}
          />
        )}
        {activeView === "vendors" && workspaceId && (
          <PartyScreen
            title="Vendors"
            mode="vendor"
            rows={data.vendors}
            workspaceId={workspaceId}
            userId={userId}
            onRefresh={refreshData}
          />
        )}
        {activeView === "items" && workspaceId && (
          <ItemsScreen
            rows={data.items}
            taxRates={data.taxRates}
            workspaceId={workspaceId}
            userId={userId}
            onRefresh={refreshData}
          />
        )}
        {activeView === "settings" && <SettingsScreen boot={boot} />}
      </main>
    </div>
  );
}

function Splash({ status, error }: { status: string; error: string | null }) {
  return (
    <div className="centered">
      <div className="brand-mark large">IT</div>
      <h1>Invoicing Tool</h1>
      <p>{error || status}</p>
    </div>
  );
}

function TopBar({
  businessName,
  status,
  onSearch,
  onRefresh
}: {
  businessName: string;
  status: string;
  onSearch: (query: string) => void;
  onRefresh: () => void;
}) {
  const [query, setQuery] = useState("");
  return (
    <header className="topbar">
      <div>
        <span className="eyebrow">Current Entity</span>
        <h1>{businessName}</h1>
      </div>
      <form
        className="search"
        onSubmit={(event) => {
          event.preventDefault();
          void onSearch(query);
        }}
      >
        <Search size={18} />
        <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search invoices, clients, GST, documents" />
      </form>
      <button className="icon-button" onClick={onRefresh} title="Refresh data">
        <RefreshCw size={18} />
      </button>
      <span className="status-badge">{status}</span>
    </header>
  );
}

function SearchResults({ results, onClear }: { results: AnyRecord[]; onClear: () => void }) {
  return (
    <section className="search-results">
      <div className="section-header">
        <h2>Search Results</h2>
        <button className="ghost-button" onClick={onClear}>Clear</button>
      </div>
      <div className="result-grid">
        {results.map((result) => (
          <div className="result-row" key={`${result.object_type}-${result.object_id}`}>
            <strong>{result.title}</strong>
            <span>{result.object_type}</span>
            <p>{result.body}</p>
          </div>
        ))}
      </div>
    </section>
  );
}

function Onboarding({ onComplete, error }: { onComplete: (payload: AnyRecord) => Promise<void>; error: string | null }) {
  const [form, setForm] = useState({
    ownerName: "Owner",
    ownerEmail: "owner@example.com",
    workspaceName: "Claim360 Accounts",
    legalName: "360 Degrees Management Services Pvt. Ltd.",
    tradeName: "Claim360",
    entityType: "Company",
    gstin: "27ABCDE1234F1Z5",
    pan: "ABCDE1234F",
    state: "Maharashtra",
    stateCode: "27",
    addressLine1: "Business Tower",
    city: "Mumbai",
    pincode: "400001",
    email: "billing@example.com",
    phone: "9999999999",
    bankName: "Demo Bank",
    accountNumber: "1234567890",
    ifsc: "DEMO0001",
    prefix: "C360"
  });
  const update = (key: string, value: string) => setForm((current) => ({ ...current, [key]: value }));

  async function submit(event: FormEvent) {
    event.preventDefault();
    await onComplete({
      user: { name: form.ownerName, email: form.ownerEmail },
      workspace: { name: form.workspaceName, country: "India", defaultCurrency: "INR", financialYearStartMonth: 4 },
      businessEntity: {
        legalName: form.legalName,
        tradeName: form.tradeName,
        entityType: form.entityType,
        gstin: form.gstin,
        pan: form.pan,
        stateCode: form.stateCode,
        email: form.email,
        phone: form.phone
      },
      address: {
        line1: form.addressLine1,
        city: form.city,
        state: form.state,
        stateCode: form.stateCode,
        pincode: form.pincode
      },
      bankAccount: {
        accountHolderName: form.legalName,
        bankName: form.bankName,
        accountNumber: form.accountNumber,
        ifsc: form.ifsc
      },
      invoiceSeries: {
        prefix: form.prefix,
        financialYear: "2026-27",
        formatPattern: "{PREFIX}/{FY}/{NUMBER}",
        paddingLength: 4
      }
    });
  }

  return (
    <div className="onboarding">
      <div className="onboarding-copy">
        <div className="brand-mark large">IT</div>
        <h1>Create your invoicing workspace</h1>
        <p>Set up the first owner, billing entity, bank details, and invoice number series.</p>
        <div className="preview-number">Next invoice: {form.prefix}/2026-27/0001</div>
      </div>
      <form className="onboarding-form" onSubmit={submit}>
        {error && <div className="error-banner">{error}</div>}
        <fieldset>
          <legend>Workspace</legend>
          <TextInput label="Owner Name" value={form.ownerName} onChange={(value) => update("ownerName", value)} />
          <TextInput label="Owner Email" value={form.ownerEmail} onChange={(value) => update("ownerEmail", value)} />
          <TextInput label="Workspace Name" value={form.workspaceName} onChange={(value) => update("workspaceName", value)} />
        </fieldset>
        <fieldset>
          <legend>Business Entity</legend>
          <TextInput label="Legal Name" value={form.legalName} onChange={(value) => update("legalName", value)} />
          <TextInput label="Trade Name" value={form.tradeName} onChange={(value) => update("tradeName", value)} />
          <TextInput label="GSTIN" value={form.gstin} onChange={(value) => update("gstin", value)} />
          <TextInput label="PAN" value={form.pan} onChange={(value) => update("pan", value)} />
          <TextInput label="State Code" value={form.stateCode} onChange={(value) => update("stateCode", value)} />
          <TextInput label="Address" value={form.addressLine1} onChange={(value) => update("addressLine1", value)} />
        </fieldset>
        <fieldset>
          <legend>Bank and Numbering</legend>
          <TextInput label="Bank Name" value={form.bankName} onChange={(value) => update("bankName", value)} />
          <TextInput label="Account Number" value={form.accountNumber} onChange={(value) => update("accountNumber", value)} />
          <TextInput label="IFSC" value={form.ifsc} onChange={(value) => update("ifsc", value)} />
          <TextInput label="Invoice Prefix" value={form.prefix} onChange={(value) => update("prefix", value)} />
        </fieldset>
        <button className="primary-button" type="submit">Finish Setup</button>
      </form>
    </div>
  );
}

function Dashboard({ data, onNavigate }: { data: AppData; onNavigate: (view: ViewKey) => void }) {
  const metrics = data.dashboard;
  return (
    <section className="screen">
      <div className="section-header">
        <div>
          <span className="eyebrow">Business Overview</span>
          <h2>Dashboard</h2>
        </div>
        <button className="primary-button" onClick={() => onNavigate("new-invoice")}>
          <Plus size={16} /> New Invoice
        </button>
      </div>
      <div className="metric-grid">
        <Metric icon={Banknote} label="Total Sales" value={formatMoney(metrics?.totalSales)} />
        <Metric icon={WalletCards} label="Collections" value={formatMoney(metrics?.collectionsReceived)} />
        <Metric icon={FileText} label="Outstanding" value={formatMoney(metrics?.outstandingReceivables)} />
        <Metric icon={Gauge} label="Output GST" value={formatMoney(metrics?.gst?.output_gst)} />
      </div>
      <div className="two-column">
        <section className="panel">
          <div className="section-header compact">
            <h3>Recent Invoices</h3>
            <button className="ghost-button" onClick={() => onNavigate("invoices")}>View all</button>
          </div>
          <DataTable
            rows={data.invoices.slice(0, 5)}
            columns={[
              ["invoice_no", "Invoice"],
              ["client_name", "Client"],
              ["grand_total", "Total"],
              ["status", "Status"]
            ]}
          />
        </section>
        <section className="panel">
          <h3>Today's Attention</h3>
          <ul className="attention-list">
            <li>{data.invoices.filter((invoice) => invoice.payment_status !== "Paid").length} unpaid invoices</li>
            <li>{metrics?.pendingSyncItems || 0} records pending sync</li>
            <li>{formatMoney(metrics?.gst?.balance_gst_payable)} estimated GST payable</li>
          </ul>
        </section>
      </div>
    </section>
  );
}

function PartyScreen({
  title,
  mode,
  rows,
  workspaceId,
  userId,
  onRefresh
}: {
  title: string;
  mode: "client" | "vendor";
  rows: AnyRecord[];
  workspaceId: string;
  userId?: string;
  onRefresh: () => Promise<void>;
}) {
  const [form, setForm] = useState({ legalName: "", gstin: "", stateCode: "", addressLine1: "" });
  async function submit(event: FormEvent) {
    event.preventDefault();
    await apiCommand(mode === "client" ? "create_client" : "create_vendor", {
      workspaceId,
      userId,
      legalName: form.legalName,
      gstin: form.gstin,
      stateCode: form.stateCode,
      addressLine1: form.addressLine1
    });
    setForm({ legalName: "", gstin: "", stateCode: "", addressLine1: "" });
    await onRefresh();
  }
  return (
    <section className="screen split-screen">
      <div>
        <div className="section-header">
          <h2>{title}</h2>
          <span className="count-pill">{rows.length}</span>
        </div>
        <DataTable
          rows={rows}
          columns={[
            ["legal_name", "Name"],
            ["gstin", "GSTIN"],
            ["state_code", "State"],
            ["status", "Status"]
          ]}
        />
      </div>
      <form className="side-form" onSubmit={submit}>
        <h3>Add {mode === "client" ? "Client" : "Vendor"}</h3>
        <TextInput label="Legal Name" value={form.legalName} onChange={(value) => setForm({ ...form, legalName: value })} required />
        <TextInput label="GSTIN" value={form.gstin} onChange={(value) => setForm({ ...form, gstin: value })} />
        <TextInput label="State Code" value={form.stateCode} onChange={(value) => setForm({ ...form, stateCode: value })} />
        <TextInput label="Address" value={form.addressLine1} onChange={(value) => setForm({ ...form, addressLine1: value })} />
        <button className="primary-button" type="submit"><Plus size={16} /> Save</button>
      </form>
    </section>
  );
}

function ItemsScreen({
  rows,
  taxRates,
  workspaceId,
  userId,
  onRefresh
}: {
  rows: AnyRecord[];
  taxRates: AnyRecord[];
  workspaceId: string;
  userId?: string;
  onRefresh: () => Promise<void>;
}) {
  const [form, setForm] = useState({ name: "", hsnSac: "", defaultRate: "0", defaultUnit: "Project", defaultTaxRateId: "" });
  const defaultTaxRateId = form.defaultTaxRateId || taxRates.find((rate) => Number(rate.total_rate) === 18)?.id || taxRates[0]?.id;
  async function submit(event: FormEvent) {
    event.preventDefault();
    await apiCommand("create_item", {
      workspaceId,
      userId,
      name: form.name,
      description: form.name,
      hsnSac: form.hsnSac,
      defaultRate: Number(form.defaultRate || 0),
      defaultUnit: form.defaultUnit,
      defaultTaxRateId
    });
    setForm({ name: "", hsnSac: "", defaultRate: "0", defaultUnit: "Project", defaultTaxRateId: "" });
    await onRefresh();
  }
  return (
    <section className="screen split-screen">
      <div>
        <div className="section-header">
          <h2>Items and Services</h2>
          <span className="count-pill">{rows.length}</span>
        </div>
        <DataTable
          rows={rows}
          columns={[
            ["name", "Name"],
            ["hsn_sac", "HSN/SAC"],
            ["default_rate", "Rate"],
            ["tax_rate_name", "GST"]
          ]}
        />
      </div>
      <form className="side-form" onSubmit={submit}>
        <h3>Add Service</h3>
        <TextInput label="Name" value={form.name} onChange={(value) => setForm({ ...form, name: value })} required />
        <TextInput label="HSN/SAC" value={form.hsnSac} onChange={(value) => setForm({ ...form, hsnSac: value })} />
        <TextInput label="Unit" value={form.defaultUnit} onChange={(value) => setForm({ ...form, defaultUnit: value })} />
        <TextInput label="Rate" type="number" value={form.defaultRate} onChange={(value) => setForm({ ...form, defaultRate: value })} />
        <label className="field">
          <span>GST Rate</span>
          <select value={defaultTaxRateId || ""} onChange={(event) => setForm({ ...form, defaultTaxRateId: event.target.value })}>
            {taxRates.map((rate) => <option key={rate.id} value={rate.id}>{rate.rate_name}</option>)}
          </select>
        </label>
        <button className="primary-button" type="submit"><Plus size={16} /> Save</button>
      </form>
    </section>
  );
}

function NewInvoice({
  workspaceId,
  businessEntityId,
  userId,
  clients,
  items,
  taxRates,
  onCreated
}: {
  workspaceId: string;
  businessEntityId: string;
  userId?: string;
  clients: AnyRecord[];
  items: AnyRecord[];
  taxRates: AnyRecord[];
  onCreated: (invoiceId: string) => Promise<void>;
}) {
  const [clientId, setClientId] = useState("");
  const [invoiceDate, setInvoiceDate] = useState(new Date().toISOString().slice(0, 10));
  const defaultTaxRateId = taxRates.find((rate) => Number(rate.total_rate) === 18)?.id || taxRates[0]?.id || "";
  const [lines, setLines] = useState([
    {
      itemId: "",
      description: "",
      hsnSac: "",
      quantity: "1",
      unit: "",
      rate: "",
      gstRateId: defaultTaxRateId,
      showQuantity: false
    }
  ]);
  const calculatedLines = useMemo(() => lines.map((line) => {
    const item = items.find((row) => row.id === line.itemId);
    const taxRate = taxRates.find((row) => row.id === (line.gstRateId || item?.default_tax_rate_id || defaultTaxRateId));
    const quantity = line.showQuantity ? Number(line.quantity || 1) : 1;
    const rate = Number(line.rate || item?.default_rate || 0);
    const taxable = quantity * rate;
    const gst = taxable * Number(taxRate?.igst_rate || 0) / 100;
    return {
      ...line,
      item,
      taxRate,
      effectiveDescription: line.description || item?.description || item?.name || "",
      quantity,
      rate,
      taxable,
      gst,
      total: taxable + gst
    };
  }), [lines, items, taxRates, defaultTaxRateId]);
  const taxable = calculatedLines.reduce((sum, line) => sum + line.taxable, 0);
  const gst = calculatedLines.reduce((sum, line) => sum + line.gst, 0);
  const total = taxable + gst;
  const validLines = calculatedLines.filter((line) => line.effectiveDescription.trim() && line.rate > 0);

  function updateLine(index: number, patch: Partial<typeof lines[number]>) {
    setLines((current) => current.map((line, lineIndex) => lineIndex === index ? { ...line, ...patch } : line));
  }

  function selectItem(index: number, itemId: string) {
    const item = items.find((row) => row.id === itemId);
    updateLine(index, {
      itemId,
      description: item?.description || item?.name || "",
      hsnSac: item?.hsn_sac || "",
      unit: item?.default_unit || "",
      rate: item?.default_rate ? String(item.default_rate) : "",
      gstRateId: item?.default_tax_rate_id || defaultTaxRateId
    });
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const result = await apiCommand<{ invoiceId: string }>("create_invoice", {
      workspaceId,
      businessEntityId,
      billToPartyId: clientId,
      invoiceDate,
      userId,
      lineItems: calculatedLines.map((line) => ({
        itemId: line.itemId || undefined,
        description: line.effectiveDescription,
        hsnSac: line.hsnSac || undefined,
        quantity: line.showQuantity ? Number(line.quantity || 1) : 1,
        showQuantity: line.showQuantity,
        unit: line.showQuantity ? line.unit || undefined : undefined,
        rate: line.rate,
        gstRateId: line.gstRateId || line.item?.default_tax_rate_id || defaultTaxRateId
      }))
    });
    await onCreated(result.invoiceId);
  }

  return (
    <section className="screen">
      <div className="section-header">
        <div>
          <span className="eyebrow">Sales Invoice</span>
          <h2>New Invoice</h2>
        </div>
        <span className="status-badge">Draft Preview</span>
      </div>
      <form className="invoice-form" onSubmit={submit}>
        <div className="panel">
          <h3>Header</h3>
          <label className="field">
            <span>Invoice Type</span>
            <select defaultValue="TaxInvoice">
              <option value="TaxInvoice">Tax Invoice</option>
              <option value="Proforma">Proforma Invoice</option>
              <option value="ExportInvoice">Export Invoice</option>
            </select>
          </label>
          <TextInput label="Invoice Date" type="date" value={invoiceDate} onChange={setInvoiceDate} />
          <label className="field">
            <span>Bill To</span>
            <select value={clientId} onChange={(event) => setClientId(event.target.value)} required>
              <option value="">Select client</option>
              {clients.map((client) => <option key={client.id} value={client.id}>{client.legal_name}</option>)}
            </select>
          </label>
        </div>
        <div className="panel">
          <h3>Line Items</h3>
          {lines.map((line, index) => {
            const calculated = calculatedLines[index];
            return (
              <div className="line-editor" key={index}>
                <label className="field">
                  <span>Saved Service Optional</span>
                  <select value={line.itemId} onChange={(event) => selectItem(index, event.target.value)}>
                    <option value="">Custom description</option>
                    {items.map((row) => <option key={row.id} value={row.id}>{row.name}</option>)}
                  </select>
                </label>
                <TextInput
                  label="Description"
                  value={line.description}
                  onChange={(value) => updateLine(index, { description: value })}
                  required
                />
                <div className="form-row">
                  <TextInput label="HSN/SAC" value={line.hsnSac} onChange={(value) => updateLine(index, { hsnSac: value })} />
                  <TextInput label={line.showQuantity ? "Rate" : "Amount"} type="number" value={line.rate} onChange={(value) => updateLine(index, { rate: value })} />
                </div>
                <label className="field checkbox-field">
                  <input
                    type="checkbox"
                    checked={line.showQuantity}
                    onChange={(event) => updateLine(index, { showQuantity: event.target.checked, quantity: event.target.checked ? line.quantity : "1" })}
                  />
                  <span>Show quantity, unit, and rate on invoice</span>
                </label>
                {line.showQuantity && (
                  <div className="form-row">
                    <TextInput label="Qty" type="number" value={line.quantity} onChange={(value) => updateLine(index, { quantity: value })} />
                    <TextInput label="Unit" value={line.unit} onChange={(value) => updateLine(index, { unit: value })} />
                  </div>
                )}
                <label className="field">
                  <span>GST Rate</span>
                  <select value={line.gstRateId || defaultTaxRateId} onChange={(event) => updateLine(index, { gstRateId: event.target.value })}>
                    {taxRates.map((rate) => <option key={rate.id} value={rate.id}>{rate.rate_name}</option>)}
                  </select>
                </label>
                <div className="line-total">
                  <span>{formatMoney(calculated?.taxable)}</span>
                  <span>GST {formatMoney(calculated?.gst)}</span>
                  <strong>{formatMoney(calculated?.total)}</strong>
                  {lines.length > 1 && (
                    <button className="icon-button" type="button" title="Remove line" onClick={() => setLines((current) => current.filter((_, lineIndex) => lineIndex !== index))}>
                      <Trash2 size={16} />
                    </button>
                  )}
                </div>
              </div>
            );
          })}
          <button
            className="ghost-button"
            type="button"
            onClick={() => setLines((current) => [...current, {
              itemId: "",
              description: "",
              hsnSac: "",
              quantity: "1",
              unit: "",
              rate: "",
              gstRateId: defaultTaxRateId,
              showQuantity: false
            }])}
          >
            <Plus size={16} /> Add Line
          </button>
        </div>
        <div className="panel invoice-preview">
          <h3>Preview</h3>
          <SummaryRow label="Taxable Value" value={formatMoney(taxable)} />
          <SummaryRow label="GST" value={formatMoney(gst)} />
          <SummaryRow label="Grand Total" value={formatMoney(total)} strong />
          <button className="primary-button wide" type="submit" disabled={!clientId || validLines.length === 0}>
            Generate Invoice
          </button>
        </div>
      </form>
    </section>
  );
}

function InvoiceScreen({
  invoices,
  selectedInvoice,
  selectedInvoiceId,
  onSelect
}: {
  invoices: AnyRecord[];
  selectedInvoice: AnyRecord | null;
  selectedInvoiceId: string | null;
  onSelect: (id: string) => void;
}) {
  return (
    <section className="screen split-screen invoices-screen">
      <div>
        <div className="section-header">
          <h2>Sales Invoices</h2>
          <span className="count-pill">{invoices.length}</span>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Invoice</th>
                <th>Client</th>
                <th>Date</th>
                <th>Total</th>
                <th>Balance</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {invoices.map((invoice) => (
                <tr
                  key={invoice.id}
                  className={selectedInvoiceId === invoice.id ? "selected" : ""}
                  onClick={() => onSelect(invoice.id)}
                >
                  <td>{invoice.invoice_no}</td>
                  <td>{invoice.client_name}</td>
                  <td>{invoice.invoice_date}</td>
                  <td>{formatMoney(invoice.grand_total)}</td>
                  <td>{formatMoney(invoice.balance_due)}</td>
                  <td><span className="status-badge">{invoice.status}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      <InvoiceDetail detail={selectedInvoice} />
    </section>
  );
}

function InvoiceDetail({ detail }: { detail: AnyRecord | null }) {
  if (!detail) {
    return <aside className="detail-panel empty">Select an invoice to view details.</aside>;
  }
  const invoice = detail.invoice;
  return (
    <aside className="detail-panel">
      <span className="eyebrow">Invoice Detail</span>
      <h2>{invoice.invoice_no}</h2>
      <SummaryRow label="Client" value={invoice.client_name} />
      <SummaryRow label="Grand Total" value={formatMoney(invoice.grand_total)} />
      <SummaryRow label="Balance" value={formatMoney(invoice.balance_due)} />
      <SummaryRow label="Status" value={invoice.status} />
      <h3>Line Items</h3>
      {detail.lineItems?.map((line: AnyRecord) => (
        <div className="line-card" key={line.id}>
          <strong>{line.description}</strong>
          <span>{Number(line.show_quantity) ? `${line.quantity} x ${formatMoney(line.rate)}` : "Quantity not shown"}</span>
          <span>{formatMoney(line.line_total)}</span>
        </div>
      ))}
      <h3>Snapshots</h3>
      {detail.partySnapshots?.map((snapshot: AnyRecord) => (
        <div className="snapshot" key={snapshot.id || snapshot.snapshot_type}>
          <strong>{snapshot.snapshot_type}</strong>
          <span>{snapshot.legal_name}</span>
          <span>{snapshot.gstin}</span>
        </div>
      ))}
      <h3>Documents</h3>
      {detail.documents?.map((document: AnyRecord) => (
        <div className="snapshot" key={document.id}>
          <strong>{document.document_type}</strong>
          <span>{document.file_name}</span>
          <span>{document.file_path_local}</span>
        </div>
      ))}
    </aside>
  );
}

function SettingsScreen({ boot }: { boot: BootstrapResult }) {
  return (
    <section className="screen">
      <div className="section-header">
        <h2>Settings</h2>
        <span className="status-badge">M1</span>
      </div>
      <div className="settings-grid">
        <div className="panel">
          <h3>Workspace</h3>
          <SummaryRow label="Name" value={boot.workspace?.name} />
          <SummaryRow label="Currency" value={boot.workspace?.default_currency || "INR"} />
        </div>
        <div className="panel">
          <h3>Business Entity</h3>
          <SummaryRow label="Legal Name" value={boot.businessEntity?.legal_name} />
          <SummaryRow label="GSTIN" value={boot.businessEntity?.gstin} />
          <SummaryRow label="State" value={boot.businessEntity?.state_code} />
        </div>
      </div>
    </section>
  );
}

function Metric({ icon: Icon, label, value }: { icon: typeof Banknote; label: string; value: string }) {
  return (
    <div className="metric">
      <Icon size={20} />
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function DataTable({ rows, columns }: { rows: AnyRecord[]; columns: Array<[string, string]> }) {
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            {columns.map(([, label]) => <th key={label}>{label}</th>)}
          </tr>
        </thead>
        <tbody>
          {rows.length === 0 && (
            <tr>
              <td colSpan={columns.length} className="empty-cell">No records yet.</td>
            </tr>
          )}
          {rows.map((row) => (
            <tr key={row.id || JSON.stringify(row)}>
              {columns.map(([key]) => <td key={key}>{formatCell(row[key])}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function TextInput({
  label,
  value,
  onChange,
  type = "text",
  required = false
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  type?: string;
  required?: boolean;
}) {
  return (
    <label className="field">
      <span>{label}</span>
      <input type={type} value={value} onChange={(event) => onChange(event.target.value)} required={required} />
    </label>
  );
}

function SummaryRow({ label, value, strong = false }: { label: string; value: unknown; strong?: boolean }) {
  return (
    <div className={strong ? "summary-row strong" : "summary-row"}>
      <span>{label}</span>
      <strong>{String(value ?? "-")}</strong>
    </div>
  );
}

function formatMoney(value: unknown) {
  const numeric = Number(value || 0);
  return new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 2 }).format(numeric);
}

function formatCell(value: unknown) {
  if (typeof value === "number") {
    return value > 999 ? formatMoney(value) : value;
  }
  return value ? String(value) : "-";
}
