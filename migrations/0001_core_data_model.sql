PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS schema_migrations (
    version TEXT PRIMARY KEY,
    applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT OR IGNORE INTO schema_migrations (version) VALUES ('0001_core_data_model');

CREATE TABLE IF NOT EXISTS workspaces (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    name TEXT NOT NULL,
    owner_user_id TEXT,
    default_currency TEXT NOT NULL DEFAULT 'INR',
    country TEXT NOT NULL DEFAULT 'India',
    financial_year_start_month INTEGER NOT NULL DEFAULT 4 CHECK (financial_year_start_month BETWEEN 1 AND 12),
    sync_enabled INTEGER NOT NULL DEFAULT 0 CHECK (sync_enabled IN (0, 1)),
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    phone TEXT,
    password_hash TEXT,
    status TEXT NOT NULL DEFAULT 'Active' CHECK (status IN ('Active', 'Inactive')),
    last_login_at TEXT,
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS user_workspace_roles (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN ('Owner', 'Admin', 'Accountant', 'DataEntry', 'Approver', 'Viewer')),
    status TEXT NOT NULL DEFAULT 'Active' CHECK (status IN ('Active', 'Inactive')),
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (user_id, workspace_id, role)
);

CREATE TABLE IF NOT EXISTS business_entities (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    legal_name TEXT NOT NULL,
    trade_name TEXT,
    entity_type TEXT NOT NULL CHECK (entity_type IN ('Individual', 'Proprietorship', 'Partnership', 'LLP', 'Company', 'Trust', 'Other')),
    gstin TEXT,
    pan TEXT,
    cin_llpin TEXT,
    registered_address_id TEXT,
    billing_address_id TEXT,
    state_code TEXT,
    email TEXT,
    phone TEXT,
    logo_document_id TEXT,
    signature_document_id TEXT,
    default_bank_account_id TEXT,
    invoice_prefix TEXT,
    default_payment_terms_id TEXT,
    status TEXT NOT NULL DEFAULT 'Active' CHECK (status IN ('Active', 'Inactive')),
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_by_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (workspace_id, legal_name, gstin)
);

CREATE TABLE IF NOT EXISTS payment_terms (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    due_days INTEGER NOT NULL DEFAULT 0 CHECK (due_days >= 0),
    description TEXT,
    is_default INTEGER NOT NULL DEFAULT 0 CHECK (is_default IN (0, 1)),
    status TEXT NOT NULL DEFAULT 'Active' CHECK (status IN ('Active', 'Inactive')),
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_by_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (workspace_id, name)
);

CREATE TABLE IF NOT EXISTS parties (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    legal_name TEXT NOT NULL,
    display_name TEXT,
    party_type TEXT NOT NULL CHECK (party_type IN ('Individual', 'Company', 'LLP', 'Firm', 'Government', 'ForeignEntity', 'Trust', 'Other')),
    gstin TEXT,
    pan TEXT,
    country TEXT NOT NULL DEFAULT 'India',
    state_code TEXT,
    default_billing_address_id TEXT,
    default_shipping_address_id TEXT,
    default_contact_id TEXT,
    default_bank_account_id TEXT,
    default_payment_terms_id TEXT REFERENCES payment_terms(id) ON DELETE SET NULL,
    credit_limit NUMERIC NOT NULL DEFAULT 0 CHECK (credit_limit >= 0),
    opening_balance NUMERIC NOT NULL DEFAULT 0,
    notes TEXT,
    status TEXT NOT NULL DEFAULT 'Active' CHECK (status IN ('Active', 'Inactive')),
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_by_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_parties_unique_gstin
ON parties (workspace_id, gstin)
WHERE gstin IS NOT NULL AND deleted_at IS NULL;

CREATE INDEX IF NOT EXISTS idx_parties_workspace_name ON parties (workspace_id, legal_name);
CREATE INDEX IF NOT EXISTS idx_parties_workspace_pan ON parties (workspace_id, pan);
CREATE INDEX IF NOT EXISTS idx_parties_sync_status ON parties (workspace_id, sync_status);

CREATE TABLE IF NOT EXISTS party_roles (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    party_id TEXT NOT NULL REFERENCES parties(id) ON DELETE CASCADE,
    role_type TEXT NOT NULL CHECK (role_type IN ('Client', 'Vendor', 'Employee', 'Government', 'Bank', 'Other')),
    is_default INTEGER NOT NULL DEFAULT 0 CHECK (is_default IN (0, 1)),
    status TEXT NOT NULL DEFAULT 'Active' CHECK (status IN ('Active', 'Inactive')),
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_by_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (party_id, role_type)
);

CREATE INDEX IF NOT EXISTS idx_party_roles_role ON party_roles (role_type, status);

CREATE TABLE IF NOT EXISTS addresses (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    owner_type TEXT NOT NULL CHECK (owner_type IN ('BusinessEntity', 'Party')),
    owner_id TEXT NOT NULL,
    address_type TEXT NOT NULL CHECK (address_type IN ('Registered', 'Billing', 'Shipping', 'Branch', 'Other')),
    line1 TEXT NOT NULL,
    line2 TEXT,
    city TEXT,
    district TEXT,
    state TEXT,
    state_code TEXT,
    pincode TEXT,
    country TEXT NOT NULL DEFAULT 'India',
    is_default INTEGER NOT NULL DEFAULT 0 CHECK (is_default IN (0, 1)),
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_by_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_addresses_owner ON addresses (workspace_id, owner_type, owner_id);

CREATE TABLE IF NOT EXISTS contact_persons (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    party_id TEXT NOT NULL REFERENCES parties(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    designation TEXT,
    email TEXT,
    phone TEXT,
    department TEXT,
    is_default_billing_contact INTEGER NOT NULL DEFAULT 0 CHECK (is_default_billing_contact IN (0, 1)),
    notes TEXT,
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_by_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_contact_persons_party ON contact_persons (party_id);

CREATE TABLE IF NOT EXISTS bank_accounts (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    owner_type TEXT NOT NULL CHECK (owner_type IN ('BusinessEntity', 'Party')),
    owner_id TEXT NOT NULL,
    account_holder_name TEXT NOT NULL,
    bank_name TEXT,
    branch_name TEXT,
    account_number TEXT,
    ifsc TEXT,
    account_type TEXT CHECK (account_type IN ('Current', 'Savings', 'OD', 'Cash', 'Other')),
    upi_id TEXT,
    qr_document_id TEXT,
    opening_balance NUMERIC NOT NULL DEFAULT 0,
    currency TEXT NOT NULL DEFAULT 'INR',
    is_default INTEGER NOT NULL DEFAULT 0 CHECK (is_default IN (0, 1)),
    status TEXT NOT NULL DEFAULT 'Active' CHECK (status IN ('Active', 'Inactive')),
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_by_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_bank_accounts_owner ON bank_accounts (workspace_id, owner_type, owner_id);

CREATE TABLE IF NOT EXISTS categories (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    category_type TEXT NOT NULL CHECK (category_type IN ('Income', 'Expense', 'Asset', 'Liability', 'Tax', 'Payment', 'Other')),
    name TEXT NOT NULL,
    parent_category_id TEXT REFERENCES categories(id) ON DELETE SET NULL,
    report_head TEXT,
    status TEXT NOT NULL DEFAULT 'Active' CHECK (status IN ('Active', 'Inactive')),
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_by_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (workspace_id, category_type, name)
);

CREATE TABLE IF NOT EXISTS tax_rates (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    workspace_id TEXT REFERENCES workspaces(id) ON DELETE CASCADE,
    country TEXT NOT NULL DEFAULT 'India',
    tax_type TEXT NOT NULL DEFAULT 'GST',
    rate_name TEXT NOT NULL,
    total_rate NUMERIC NOT NULL CHECK (total_rate >= 0),
    cgst_rate NUMERIC NOT NULL DEFAULT 0 CHECK (cgst_rate >= 0),
    sgst_rate NUMERIC NOT NULL DEFAULT 0 CHECK (sgst_rate >= 0),
    igst_rate NUMERIC NOT NULL DEFAULT 0 CHECK (igst_rate >= 0),
    effective_from TEXT NOT NULL,
    effective_to TEXT,
    status TEXT NOT NULL DEFAULT 'Active' CHECK (status IN ('Active', 'Inactive')),
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (effective_to IS NULL OR effective_to >= effective_from)
);

CREATE TABLE IF NOT EXISTS items (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    item_type TEXT NOT NULL CHECK (item_type IN ('Product', 'Service')),
    name TEXT NOT NULL,
    description TEXT,
    hsn_sac TEXT,
    default_unit TEXT,
    default_rate NUMERIC NOT NULL DEFAULT 0 CHECK (default_rate >= 0),
    default_tax_rate_id TEXT REFERENCES tax_rates(id) ON DELETE SET NULL,
    income_category_id TEXT REFERENCES categories(id) ON DELETE SET NULL,
    expense_category_id TEXT REFERENCES categories(id) ON DELETE SET NULL,
    status TEXT NOT NULL DEFAULT 'Active' CHECK (status IN ('Active', 'Inactive')),
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_by_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (workspace_id, name)
);

CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    owner_type TEXT NOT NULL CHECK (owner_type IN ('Invoice', 'PurchaseBill', 'Payment', 'Party', 'BusinessEntity', 'Template', 'Report', 'GSTFiling', 'Expense', 'Other')),
    owner_id TEXT,
    document_type TEXT NOT NULL CHECK (document_type IN ('InvoiceDOCX', 'InvoicePDF', 'PurchaseBill', 'PaymentProof', 'GSTChallan', 'GSTReturn', 'Template', 'ReportPDF', 'ReportExcel', 'ReportZIP', 'Logo', 'Signature', 'QRCode', 'Attachment', 'Other')),
    file_name TEXT NOT NULL,
    original_file_name TEXT,
    file_path_local TEXT NOT NULL,
    file_path_remote TEXT,
    mime_type TEXT,
    file_size INTEGER CHECK (file_size IS NULL OR file_size >= 0),
    file_hash TEXT,
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    uploaded_by_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_documents_owner ON documents (workspace_id, owner_type, owner_id);
CREATE INDEX IF NOT EXISTS idx_documents_hash ON documents (workspace_id, file_hash);

CREATE TABLE IF NOT EXISTS templates (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    business_entity_id TEXT REFERENCES business_entities(id) ON DELETE CASCADE,
    template_type TEXT NOT NULL CHECK (template_type IN ('TaxInvoice', 'Proforma', 'ExportInvoice', 'CreditNote', 'DebitNote', 'PurchaseOrder', 'Report')),
    name TEXT NOT NULL,
    file_document_id TEXT REFERENCES documents(id) ON DELETE SET NULL,
    version_number INTEGER NOT NULL DEFAULT 1 CHECK (version_number > 0),
    required_tags_json TEXT NOT NULL DEFAULT '[]',
    detected_tags_json TEXT NOT NULL DEFAULT '[]',
    validation_status TEXT NOT NULL DEFAULT 'Warning' CHECK (validation_status IN ('Valid', 'Invalid', 'Warning')),
    designer_manifest_json TEXT,
    is_default INTEGER NOT NULL DEFAULT 0 CHECK (is_default IN (0, 1)),
    status TEXT NOT NULL DEFAULT 'Active' CHECK (status IN ('Active', 'Inactive')),
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_by_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (workspace_id, business_entity_id, template_type, name)
);

CREATE TABLE IF NOT EXISTS invoice_series (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    business_entity_id TEXT NOT NULL REFERENCES business_entities(id) ON DELETE CASCADE,
    document_type TEXT NOT NULL CHECK (document_type IN ('TaxInvoice', 'Proforma', 'ExportInvoice', 'CreditNote', 'DebitNote', 'PurchaseOrder')),
    prefix TEXT NOT NULL,
    financial_year TEXT,
    current_number INTEGER NOT NULL DEFAULT 0 CHECK (current_number >= 0),
    padding_length INTEGER NOT NULL DEFAULT 4 CHECK (padding_length BETWEEN 1 AND 12),
    reset_frequency TEXT NOT NULL DEFAULT 'FY' CHECK (reset_frequency IN ('Never', 'Monthly', 'FY')),
    format_pattern TEXT NOT NULL DEFAULT '{PREFIX}/{FY}/{NUMBER}',
    status TEXT NOT NULL DEFAULT 'Active' CHECK (status IN ('Active', 'Inactive')),
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_by_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (business_entity_id, document_type, financial_year, prefix)
);

CREATE TABLE IF NOT EXISTS invoices (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    business_entity_id TEXT NOT NULL REFERENCES business_entities(id) ON DELETE RESTRICT,
    bill_to_party_id TEXT NOT NULL REFERENCES parties(id) ON DELETE RESTRICT,
    ship_to_party_id TEXT REFERENCES parties(id) ON DELETE SET NULL,
    invoice_type TEXT NOT NULL CHECK (invoice_type IN ('TaxInvoice', 'Proforma', 'ExportInvoice', 'CreditNote', 'DebitNote', 'BillOfSupply')),
    invoice_no TEXT,
    invoice_series_id TEXT REFERENCES invoice_series(id) ON DELETE SET NULL,
    invoice_date TEXT NOT NULL,
    due_date TEXT,
    place_of_supply_state_code TEXT,
    currency TEXT NOT NULL DEFAULT 'INR',
    exchange_rate NUMERIC NOT NULL DEFAULT 1 CHECK (exchange_rate > 0),
    tax_treatment TEXT NOT NULL CHECK (tax_treatment IN ('IntraState', 'InterState', 'Export', 'SEZ', 'RCM', 'Exempt', 'NilRated')),
    status TEXT NOT NULL DEFAULT 'Draft' CHECK (status IN ('Draft', 'Generated', 'Sent', 'Paid', 'PartiallyPaid', 'Overdue', 'Cancelled', 'WrittenOff', 'Disputed', 'Refunded', 'CreditNoteIssued')),
    payment_status TEXT NOT NULL DEFAULT 'Unpaid' CHECK (payment_status IN ('Unpaid', 'PartiallyPaid', 'Paid', 'Overpaid')),
    taxable_total NUMERIC NOT NULL DEFAULT 0 CHECK (taxable_total >= 0),
    discount_total NUMERIC NOT NULL DEFAULT 0 CHECK (discount_total >= 0),
    cgst_total NUMERIC NOT NULL DEFAULT 0 CHECK (cgst_total >= 0),
    sgst_total NUMERIC NOT NULL DEFAULT 0 CHECK (sgst_total >= 0),
    igst_total NUMERIC NOT NULL DEFAULT 0 CHECK (igst_total >= 0),
    total_tax NUMERIC NOT NULL DEFAULT 0 CHECK (total_tax >= 0),
    round_off NUMERIC NOT NULL DEFAULT 0,
    grand_total NUMERIC NOT NULL DEFAULT 0 CHECK (grand_total >= 0),
    amount_received NUMERIC NOT NULL DEFAULT 0 CHECK (amount_received >= 0),
    balance_due NUMERIC NOT NULL DEFAULT 0 CHECK (balance_due >= 0),
    amount_in_words TEXT,
    template_id TEXT REFERENCES templates(id) ON DELETE SET NULL,
    generated_docx_document_id TEXT REFERENCES documents(id) ON DELETE SET NULL,
    generated_pdf_document_id TEXT REFERENCES documents(id) ON DELETE SET NULL,
    notes TEXT,
    terms_and_conditions TEXT,
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_by_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    approved_by_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (due_date IS NULL OR due_date >= invoice_date)
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_invoices_unique_active_invoice_no
ON invoices (business_entity_id, invoice_no)
WHERE invoice_no IS NOT NULL AND deleted_at IS NULL;

CREATE INDEX IF NOT EXISTS idx_invoices_party ON invoices (workspace_id, bill_to_party_id, invoice_date);
CREATE INDEX IF NOT EXISTS idx_invoices_status ON invoices (workspace_id, status, payment_status);
CREATE INDEX IF NOT EXISTS idx_invoices_sync_status ON invoices (workspace_id, sync_status);

CREATE TABLE IF NOT EXISTS invoice_party_snapshots (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    invoice_id TEXT NOT NULL REFERENCES invoices(id) ON DELETE CASCADE,
    snapshot_type TEXT NOT NULL CHECK (snapshot_type IN ('BillFrom', 'BillTo', 'ShipTo')),
    source_entity_type TEXT NOT NULL CHECK (source_entity_type IN ('BusinessEntity', 'Party')),
    source_entity_id TEXT NOT NULL,
    legal_name TEXT NOT NULL,
    gstin TEXT,
    pan TEXT,
    address_text TEXT,
    state TEXT,
    state_code TEXT,
    country TEXT,
    email TEXT,
    phone TEXT,
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (invoice_id, snapshot_type)
);

CREATE TABLE IF NOT EXISTS invoice_tax_snapshots (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    invoice_id TEXT NOT NULL REFERENCES invoices(id) ON DELETE CASCADE,
    source_tax_rate_id TEXT REFERENCES tax_rates(id) ON DELETE SET NULL,
    rate_name TEXT NOT NULL,
    total_rate NUMERIC NOT NULL DEFAULT 0,
    cgst_rate NUMERIC NOT NULL DEFAULT 0,
    sgst_rate NUMERIC NOT NULL DEFAULT 0,
    igst_rate NUMERIC NOT NULL DEFAULT 0,
    taxable_amount NUMERIC NOT NULL DEFAULT 0,
    cgst_amount NUMERIC NOT NULL DEFAULT 0,
    sgst_amount NUMERIC NOT NULL DEFAULT 0,
    igst_amount NUMERIC NOT NULL DEFAULT 0,
    total_tax NUMERIC NOT NULL DEFAULT 0,
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS invoice_template_snapshots (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    invoice_id TEXT NOT NULL REFERENCES invoices(id) ON DELETE CASCADE,
    template_id TEXT REFERENCES templates(id) ON DELETE SET NULL,
    template_name TEXT NOT NULL,
    template_version INTEGER NOT NULL,
    detected_tags_json TEXT NOT NULL DEFAULT '[]',
    designer_manifest_json TEXT,
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (invoice_id)
);

CREATE TABLE IF NOT EXISTS invoice_bank_snapshots (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    invoice_id TEXT NOT NULL REFERENCES invoices(id) ON DELETE CASCADE,
    source_bank_account_id TEXT REFERENCES bank_accounts(id) ON DELETE SET NULL,
    account_holder_name TEXT,
    bank_name TEXT,
    branch_name TEXT,
    account_number_masked TEXT,
    ifsc TEXT,
    upi_id TEXT,
    qr_document_id TEXT REFERENCES documents(id) ON DELETE SET NULL,
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (invoice_id)
);

CREATE TABLE IF NOT EXISTS invoice_line_items (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    invoice_id TEXT NOT NULL REFERENCES invoices(id) ON DELETE CASCADE,
    item_id TEXT REFERENCES items(id) ON DELETE SET NULL,
    description TEXT NOT NULL,
    hsn_sac TEXT,
    quantity NUMERIC NOT NULL CHECK (quantity > 0),
    unit TEXT,
    rate NUMERIC NOT NULL CHECK (rate >= 0),
    discount_type TEXT CHECK (discount_type IN ('Flat', 'Percentage')),
    discount_value NUMERIC NOT NULL DEFAULT 0 CHECK (discount_value >= 0),
    taxable_value NUMERIC NOT NULL CHECK (taxable_value >= 0),
    gst_rate_id TEXT REFERENCES tax_rates(id) ON DELETE SET NULL,
    cgst_rate NUMERIC NOT NULL DEFAULT 0 CHECK (cgst_rate >= 0),
    sgst_rate NUMERIC NOT NULL DEFAULT 0 CHECK (sgst_rate >= 0),
    igst_rate NUMERIC NOT NULL DEFAULT 0 CHECK (igst_rate >= 0),
    cgst_amount NUMERIC NOT NULL DEFAULT 0 CHECK (cgst_amount >= 0),
    sgst_amount NUMERIC NOT NULL DEFAULT 0 CHECK (sgst_amount >= 0),
    igst_amount NUMERIC NOT NULL DEFAULT 0 CHECK (igst_amount >= 0),
    line_total NUMERIC NOT NULL CHECK (line_total >= 0),
    sort_order INTEGER NOT NULL DEFAULT 1 CHECK (sort_order > 0),
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_invoice_line_items_invoice ON invoice_line_items (invoice_id, sort_order);

CREATE TABLE IF NOT EXISTS purchase_bills (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    business_entity_id TEXT NOT NULL REFERENCES business_entities(id) ON DELETE RESTRICT,
    vendor_party_id TEXT NOT NULL REFERENCES parties(id) ON DELETE RESTRICT,
    vendor_invoice_no TEXT NOT NULL,
    bill_date TEXT NOT NULL,
    due_date TEXT,
    expense_category_id TEXT REFERENCES categories(id) ON DELETE SET NULL,
    tax_treatment TEXT NOT NULL CHECK (tax_treatment IN ('IntraState', 'InterState', 'RCM', 'Import', 'Exempt', 'NilRated')),
    taxable_total NUMERIC NOT NULL DEFAULT 0 CHECK (taxable_total >= 0),
    cgst_total NUMERIC NOT NULL DEFAULT 0 CHECK (cgst_total >= 0),
    sgst_total NUMERIC NOT NULL DEFAULT 0 CHECK (sgst_total >= 0),
    igst_total NUMERIC NOT NULL DEFAULT 0 CHECK (igst_total >= 0),
    total_tax NUMERIC NOT NULL DEFAULT 0 CHECK (total_tax >= 0),
    grand_total NUMERIC NOT NULL DEFAULT 0 CHECK (grand_total >= 0),
    amount_paid NUMERIC NOT NULL DEFAULT 0 CHECK (amount_paid >= 0),
    balance_due NUMERIC NOT NULL DEFAULT 0 CHECK (balance_due >= 0),
    gst_claim_status TEXT NOT NULL DEFAULT 'PendingReview' CHECK (gst_claim_status IN ('Claimable', 'NotClaimable', 'PartiallyClaimable', 'PendingReview', 'Claimed')),
    payment_status TEXT NOT NULL DEFAULT 'Unpaid' CHECK (payment_status IN ('Unpaid', 'PartiallyPaid', 'Paid')),
    status TEXT NOT NULL DEFAULT 'Draft' CHECK (status IN ('Draft', 'Confirmed', 'Disputed', 'Cancelled')),
    document_id TEXT REFERENCES documents(id) ON DELETE SET NULL,
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_by_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (due_date IS NULL OR due_date >= bill_date)
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_purchase_bills_unique_vendor_invoice
ON purchase_bills (workspace_id, vendor_party_id, vendor_invoice_no)
WHERE deleted_at IS NULL;

CREATE INDEX IF NOT EXISTS idx_purchase_bills_vendor ON purchase_bills (workspace_id, vendor_party_id, bill_date);

CREATE TABLE IF NOT EXISTS purchase_bill_line_items (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    purchase_bill_id TEXT NOT NULL REFERENCES purchase_bills(id) ON DELETE CASCADE,
    item_id TEXT REFERENCES items(id) ON DELETE SET NULL,
    category_id TEXT REFERENCES categories(id) ON DELETE SET NULL,
    description TEXT NOT NULL,
    hsn_sac TEXT,
    quantity NUMERIC NOT NULL DEFAULT 1 CHECK (quantity > 0),
    unit TEXT,
    rate NUMERIC NOT NULL CHECK (rate >= 0),
    taxable_value NUMERIC NOT NULL CHECK (taxable_value >= 0),
    gst_rate_id TEXT REFERENCES tax_rates(id) ON DELETE SET NULL,
    cgst_amount NUMERIC NOT NULL DEFAULT 0 CHECK (cgst_amount >= 0),
    sgst_amount NUMERIC NOT NULL DEFAULT 0 CHECK (sgst_amount >= 0),
    igst_amount NUMERIC NOT NULL DEFAULT 0 CHECK (igst_amount >= 0),
    line_total NUMERIC NOT NULL CHECK (line_total >= 0),
    sort_order INTEGER NOT NULL DEFAULT 1 CHECK (sort_order > 0),
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS expenses (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    business_entity_id TEXT NOT NULL REFERENCES business_entities(id) ON DELETE RESTRICT,
    vendor_party_id TEXT REFERENCES parties(id) ON DELETE SET NULL,
    expense_date TEXT NOT NULL,
    category_id TEXT NOT NULL REFERENCES categories(id) ON DELETE RESTRICT,
    description TEXT NOT NULL,
    amount_before_tax NUMERIC NOT NULL DEFAULT 0 CHECK (amount_before_tax >= 0),
    tax_amount NUMERIC NOT NULL DEFAULT 0 CHECK (tax_amount >= 0),
    total_amount NUMERIC NOT NULL DEFAULT 0 CHECK (total_amount >= 0),
    payment_method TEXT CHECK (payment_method IN ('Cash', 'Bank', 'UPI', 'Card', 'Cheque', 'Other')),
    bank_account_id TEXT REFERENCES bank_accounts(id) ON DELETE SET NULL,
    gst_claimable TEXT NOT NULL DEFAULT 'No' CHECK (gst_claimable IN ('Yes', 'No', 'Partial')),
    payment_status TEXT NOT NULL DEFAULT 'Pending' CHECK (payment_status IN ('Paid', 'Pending')),
    document_id TEXT REFERENCES documents(id) ON DELETE SET NULL,
    notes TEXT,
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_by_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS payments (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    business_entity_id TEXT NOT NULL REFERENCES business_entities(id) ON DELETE RESTRICT,
    payment_direction TEXT NOT NULL CHECK (payment_direction IN ('Inbound', 'Outbound')),
    party_id TEXT REFERENCES parties(id) ON DELETE SET NULL,
    payment_date TEXT NOT NULL,
    payment_mode TEXT NOT NULL CHECK (payment_mode IN ('Bank', 'UPI', 'Cash', 'Cheque', 'Card', 'Other')),
    bank_account_id TEXT REFERENCES bank_accounts(id) ON DELETE SET NULL,
    party_bank_account_id TEXT REFERENCES bank_accounts(id) ON DELETE SET NULL,
    gross_amount NUMERIC NOT NULL CHECK (gross_amount >= 0),
    tds_amount NUMERIC NOT NULL DEFAULT 0 CHECK (tds_amount >= 0),
    bank_charges NUMERIC NOT NULL DEFAULT 0 CHECK (bank_charges >= 0),
    net_amount NUMERIC NOT NULL CHECK (net_amount >= 0),
    reference_no TEXT,
    status TEXT NOT NULL DEFAULT 'Draft' CHECK (status IN ('Draft', 'Confirmed', 'Reconciled', 'Cancelled')),
    unallocated_amount NUMERIC NOT NULL DEFAULT 0 CHECK (unallocated_amount >= 0),
    document_id TEXT REFERENCES documents(id) ON DELETE SET NULL,
    notes TEXT,
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_by_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (net_amount <= gross_amount),
    CHECK (unallocated_amount <= gross_amount)
);

CREATE INDEX IF NOT EXISTS idx_payments_party ON payments (workspace_id, party_id, payment_date);
CREATE INDEX IF NOT EXISTS idx_payments_reference ON payments (workspace_id, reference_no);

CREATE TABLE IF NOT EXISTS payment_allocations (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    payment_id TEXT NOT NULL REFERENCES payments(id) ON DELETE CASCADE,
    target_type TEXT NOT NULL CHECK (target_type IN ('SalesInvoice', 'PurchaseBill', 'Expense', 'Advance')),
    target_id TEXT,
    allocated_amount NUMERIC NOT NULL CHECK (allocated_amount >= 0),
    tds_allocated NUMERIC NOT NULL DEFAULT 0 CHECK (tds_allocated >= 0),
    bank_charges_allocated NUMERIC NOT NULL DEFAULT 0 CHECK (bank_charges_allocated >= 0),
    allocation_date TEXT NOT NULL,
    notes TEXT,
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_by_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_payment_allocations_payment ON payment_allocations (payment_id);
CREATE INDEX IF NOT EXISTS idx_payment_allocations_target ON payment_allocations (target_type, target_id);

CREATE TABLE IF NOT EXISTS tax_ledger_entries (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    business_entity_id TEXT NOT NULL REFERENCES business_entities(id) ON DELETE RESTRICT,
    source_type TEXT NOT NULL CHECK (source_type IN ('SalesInvoice', 'PurchaseBill', 'Expense', 'GSTPayment', 'CreditNote', 'DebitNote', 'Adjustment')),
    source_id TEXT NOT NULL,
    tax_period TEXT NOT NULL,
    tax_direction TEXT NOT NULL CHECK (tax_direction IN ('Output', 'Input', 'Payment', 'Adjustment')),
    cgst_amount NUMERIC NOT NULL DEFAULT 0 CHECK (cgst_amount >= 0),
    sgst_amount NUMERIC NOT NULL DEFAULT 0 CHECK (sgst_amount >= 0),
    igst_amount NUMERIC NOT NULL DEFAULT 0 CHECK (igst_amount >= 0),
    total_tax NUMERIC NOT NULL DEFAULT 0 CHECK (total_tax >= 0),
    claim_status TEXT NOT NULL DEFAULT 'Pending' CHECK (claim_status IN ('Claimable', 'NotClaimable', 'Claimed', 'Pending')),
    filing_status TEXT NOT NULL DEFAULT 'Pending' CHECK (filing_status IN ('Pending', 'Filed', 'Adjusted')),
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_by_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_tax_ledger_period ON tax_ledger_entries (workspace_id, business_entity_id, tax_period, tax_direction);
CREATE INDEX IF NOT EXISTS idx_tax_ledger_source ON tax_ledger_entries (source_type, source_id);

CREATE TABLE IF NOT EXISTS gst_filings (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    business_entity_id TEXT NOT NULL REFERENCES business_entities(id) ON DELETE CASCADE,
    filing_period TEXT NOT NULL,
    period_from TEXT NOT NULL,
    period_to TEXT NOT NULL,
    gstr1_status TEXT NOT NULL DEFAULT 'Pending' CHECK (gstr1_status IN ('Pending', 'FilePrepared', 'Filed')),
    gstr3b_status TEXT NOT NULL DEFAULT 'Pending' CHECK (gstr3b_status IN ('Pending', 'FilePrepared', 'Filed')),
    filing_date TEXT,
    gst_paid NUMERIC NOT NULL DEFAULT 0 CHECK (gst_paid >= 0),
    challan_number TEXT,
    filed_by_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    remarks TEXT,
    attachment_document_id TEXT REFERENCES documents(id) ON DELETE SET NULL,
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_by_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (period_to >= period_from),
    UNIQUE (business_entity_id, filing_period)
);

CREATE TABLE IF NOT EXISTS report_runs (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    business_entity_id TEXT REFERENCES business_entities(id) ON DELETE SET NULL,
    report_type TEXT NOT NULL,
    period_from TEXT,
    period_to TEXT,
    filters_json TEXT NOT NULL DEFAULT '{}',
    generated_by_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    status TEXT NOT NULL CHECK (status IN ('Generated', 'Failed')),
    document_id TEXT REFERENCES documents(id) ON DELETE SET NULL,
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (period_from IS NULL OR period_to IS NULL OR period_to >= period_from)
);

CREATE TABLE IF NOT EXISTS recurring_rules (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    business_entity_id TEXT NOT NULL REFERENCES business_entities(id) ON DELETE CASCADE,
    party_id TEXT REFERENCES parties(id) ON DELETE SET NULL,
    rule_type TEXT NOT NULL CHECK (rule_type IN ('Invoice', 'Expense', 'PurchaseBill')),
    frequency TEXT NOT NULL CHECK (frequency IN ('Monthly', 'Quarterly', 'Yearly', 'Custom')),
    interval_count INTEGER NOT NULL DEFAULT 1 CHECK (interval_count > 0),
    start_date TEXT NOT NULL,
    end_date TEXT,
    next_run_date TEXT,
    template_id TEXT REFERENCES templates(id) ON DELETE SET NULL,
    payload_json TEXT NOT NULL DEFAULT '{}',
    auto_generate INTEGER NOT NULL DEFAULT 0 CHECK (auto_generate IN (0, 1)),
    auto_save_as_draft INTEGER NOT NULL DEFAULT 1 CHECK (auto_save_as_draft IN (0, 1)),
    reminder_enabled INTEGER NOT NULL DEFAULT 1 CHECK (reminder_enabled IN (0, 1)),
    status TEXT NOT NULL DEFAULT 'Active' CHECK (status IN ('Active', 'Paused', 'Completed', 'Inactive')),
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_by_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (end_date IS NULL OR end_date >= start_date)
);

CREATE TABLE IF NOT EXISTS reminders (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    reminder_type TEXT NOT NULL CHECK (reminder_type IN ('InvoiceDue', 'InvoiceOverdue', 'VendorPaymentDue', 'GSTFilingDue', 'GSTPaymentDue', 'RecurringInvoiceDue', 'MissingAttachment', 'PendingSync', 'BackupDue', 'Other')),
    target_type TEXT NOT NULL,
    target_id TEXT,
    due_at TEXT NOT NULL,
    title TEXT NOT NULL,
    message TEXT,
    status TEXT NOT NULL DEFAULT 'Pending' CHECK (status IN ('Pending', 'Done', 'Dismissed', 'Snoozed')),
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_by_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS sync_events (
    id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    event_type TEXT NOT NULL CHECK (event_type IN ('Push', 'Pull', 'Conflict', 'Retry', 'Failure', 'Success', 'DeviceAuthorization')),
    object_type TEXT,
    object_id TEXT,
    status TEXT NOT NULL CHECK (status IN ('Started', 'Succeeded', 'Failed', 'Conflict')),
    message TEXT,
    payload_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS sync_outbox (
    id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    object_type TEXT NOT NULL,
    object_id TEXT NOT NULL,
    operation TEXT NOT NULL CHECK (operation IN ('Create', 'Update', 'Delete')),
    object_version INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'Pending' CHECK (status IN ('Pending', 'Processing', 'Synced', 'Failed', 'Conflict')),
    retry_count INTEGER NOT NULL DEFAULT 0 CHECK (retry_count >= 0),
    last_error TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_sync_outbox_status ON sync_outbox (workspace_id, status, created_at);
CREATE INDEX IF NOT EXISTS idx_sync_outbox_object ON sync_outbox (object_type, object_id);

CREATE TABLE IF NOT EXISTS audit_logs (
    id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    action TEXT NOT NULL CHECK (action IN ('Create', 'Edit', 'Delete', 'Generate', 'Cancel', 'Sync', 'Approve', 'Restore', 'Backup')),
    object_type TEXT NOT NULL,
    object_id TEXT,
    old_values_json TEXT,
    new_values_json TEXT,
    timestamp TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    device_id TEXT,
    ip_address TEXT
);

CREATE INDEX IF NOT EXISTS idx_audit_logs_object ON audit_logs (workspace_id, object_type, object_id);
CREATE INDEX IF NOT EXISTS idx_audit_logs_time ON audit_logs (workspace_id, timestamp);

CREATE TABLE IF NOT EXISTS app_settings (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    setting_key TEXT NOT NULL,
    setting_value_json TEXT NOT NULL,
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_by_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (workspace_id, setting_key)
);

CREATE VIEW IF NOT EXISTS client_parties AS
SELECT p.*
FROM parties p
JOIN party_roles pr ON pr.party_id = p.id
WHERE pr.role_type = 'Client'
  AND pr.status = 'Active'
  AND pr.deleted_at IS NULL
  AND p.deleted_at IS NULL;

CREATE VIEW IF NOT EXISTS vendor_parties AS
SELECT p.*
FROM parties p
JOIN party_roles pr ON pr.party_id = p.id
WHERE pr.role_type = 'Vendor'
  AND pr.status = 'Active'
  AND pr.deleted_at IS NULL
  AND p.deleted_at IS NULL;

CREATE VIEW IF NOT EXISTS receivables AS
SELECT
    i.workspace_id,
    i.business_entity_id,
    i.bill_to_party_id AS party_id,
    i.id AS invoice_id,
    i.invoice_no,
    i.invoice_date,
    i.due_date,
    i.grand_total,
    i.amount_received,
    i.balance_due,
    i.payment_status,
    i.status
FROM invoices i
WHERE i.deleted_at IS NULL
  AND i.invoice_type IN ('TaxInvoice', 'ExportInvoice', 'BillOfSupply')
  AND i.status NOT IN ('Draft', 'Cancelled')
  AND i.balance_due > 0;

CREATE VIEW IF NOT EXISTS payables AS
SELECT
    pb.workspace_id,
    pb.business_entity_id,
    pb.vendor_party_id AS party_id,
    pb.id AS purchase_bill_id,
    pb.vendor_invoice_no,
    pb.bill_date,
    pb.due_date,
    pb.grand_total,
    pb.amount_paid,
    pb.balance_due,
    pb.payment_status,
    pb.status
FROM purchase_bills pb
WHERE pb.deleted_at IS NULL
  AND pb.status NOT IN ('Draft', 'Cancelled')
  AND pb.balance_due > 0;

CREATE VIRTUAL TABLE IF NOT EXISTS universal_search USING fts5(
    workspace_id UNINDEXED,
    object_type UNINDEXED,
    object_id UNINDEXED,
    title,
    body
);

CREATE TRIGGER IF NOT EXISTS trg_parties_search_insert
AFTER INSERT ON parties
WHEN NEW.deleted_at IS NULL
BEGIN
    INSERT INTO universal_search (workspace_id, object_type, object_id, title, body)
    VALUES (NEW.workspace_id, 'Party', NEW.id, COALESCE(NEW.display_name, NEW.legal_name), COALESCE(NEW.legal_name, '') || ' ' || COALESCE(NEW.gstin, '') || ' ' || COALESCE(NEW.pan, '') || ' ' || COALESCE(NEW.notes, ''));
END;

CREATE TRIGGER IF NOT EXISTS trg_parties_search_update
AFTER UPDATE ON parties
BEGIN
    DELETE FROM universal_search WHERE object_type = 'Party' AND object_id = OLD.id;
    INSERT INTO universal_search (workspace_id, object_type, object_id, title, body)
    SELECT NEW.workspace_id, 'Party', NEW.id, COALESCE(NEW.display_name, NEW.legal_name), COALESCE(NEW.legal_name, '') || ' ' || COALESCE(NEW.gstin, '') || ' ' || COALESCE(NEW.pan, '') || ' ' || COALESCE(NEW.notes, '')
    WHERE NEW.deleted_at IS NULL;
END;

CREATE TRIGGER IF NOT EXISTS trg_party_roles_search_insert
AFTER INSERT ON party_roles
WHEN NEW.deleted_at IS NULL
BEGIN
    INSERT INTO universal_search (workspace_id, object_type, object_id, title, body)
    SELECT p.workspace_id, 'PartyRole', NEW.id, NEW.role_type, p.legal_name || ' ' || COALESCE(p.gstin, '')
    FROM parties p
    WHERE p.id = NEW.party_id;
END;

CREATE TRIGGER IF NOT EXISTS trg_invoices_search_insert
AFTER INSERT ON invoices
WHEN NEW.deleted_at IS NULL
BEGIN
    INSERT INTO universal_search (workspace_id, object_type, object_id, title, body)
    VALUES (NEW.workspace_id, 'Invoice', NEW.id, COALESCE(NEW.invoice_no, NEW.id), NEW.invoice_type || ' ' || NEW.status || ' ' || NEW.payment_status || ' ' || COALESCE(NEW.notes, ''));
END;

CREATE TRIGGER IF NOT EXISTS trg_invoices_search_update
AFTER UPDATE ON invoices
BEGIN
    DELETE FROM universal_search WHERE object_type = 'Invoice' AND object_id = OLD.id;
    INSERT INTO universal_search (workspace_id, object_type, object_id, title, body)
    SELECT NEW.workspace_id, 'Invoice', NEW.id, COALESCE(NEW.invoice_no, NEW.id), NEW.invoice_type || ' ' || NEW.status || ' ' || NEW.payment_status || ' ' || COALESCE(NEW.notes, '')
    WHERE NEW.deleted_at IS NULL;
END;

CREATE TRIGGER IF NOT EXISTS trg_purchase_bills_search_insert
AFTER INSERT ON purchase_bills
WHEN NEW.deleted_at IS NULL
BEGIN
    INSERT INTO universal_search (workspace_id, object_type, object_id, title, body)
    VALUES (NEW.workspace_id, 'PurchaseBill', NEW.id, NEW.vendor_invoice_no, NEW.status || ' ' || NEW.payment_status || ' ' || NEW.gst_claim_status);
END;

CREATE TRIGGER IF NOT EXISTS trg_payments_search_insert
AFTER INSERT ON payments
WHEN NEW.deleted_at IS NULL
BEGIN
    INSERT INTO universal_search (workspace_id, object_type, object_id, title, body)
    VALUES (NEW.workspace_id, 'Payment', NEW.id, COALESCE(NEW.reference_no, NEW.id), NEW.payment_direction || ' ' || NEW.payment_mode || ' ' || NEW.status || ' ' || NEW.gross_amount);
END;

CREATE TRIGGER IF NOT EXISTS trg_expenses_search_insert
AFTER INSERT ON expenses
WHEN NEW.deleted_at IS NULL
BEGIN
    INSERT INTO universal_search (workspace_id, object_type, object_id, title, body)
    VALUES (NEW.workspace_id, 'Expense', NEW.id, NEW.description, NEW.payment_status || ' ' || NEW.gst_claimable || ' ' || NEW.total_amount);
END;

CREATE TRIGGER IF NOT EXISTS trg_documents_search_insert
AFTER INSERT ON documents
WHEN NEW.deleted_at IS NULL
BEGIN
    INSERT INTO universal_search (workspace_id, object_type, object_id, title, body)
    VALUES (NEW.workspace_id, 'Document', NEW.id, NEW.file_name, COALESCE(NEW.original_file_name, '') || ' ' || NEW.document_type || ' ' || COALESCE(NEW.mime_type, ''));
END;

CREATE TRIGGER IF NOT EXISTS trg_gst_filings_search_insert
AFTER INSERT ON gst_filings
WHEN NEW.deleted_at IS NULL
BEGIN
    INSERT INTO universal_search (workspace_id, object_type, object_id, title, body)
    VALUES (NEW.workspace_id, 'GSTFiling', NEW.id, NEW.filing_period, NEW.gstr1_status || ' ' || NEW.gstr3b_status || ' ' || COALESCE(NEW.challan_number, ''));
END;

CREATE TRIGGER IF NOT EXISTS trg_report_runs_search_insert
AFTER INSERT ON report_runs
WHEN NEW.deleted_at IS NULL
BEGIN
    INSERT INTO universal_search (workspace_id, object_type, object_id, title, body)
    VALUES (NEW.workspace_id, 'ReportRun', NEW.id, NEW.report_type, NEW.status || ' ' || COALESCE(NEW.filters_json, ''));
END;

CREATE TRIGGER IF NOT EXISTS trg_business_entities_sync_insert
AFTER INSERT ON business_entities
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    VALUES (lower(hex(randomblob(16))), NEW.workspace_id, 'BusinessEntity', NEW.id, 'Create', NEW.version);
END;

CREATE TRIGGER IF NOT EXISTS trg_business_entities_sync_update
AFTER UPDATE ON business_entities
WHEN NEW.deleted_at IS NULL
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    VALUES (lower(hex(randomblob(16))), NEW.workspace_id, 'BusinessEntity', NEW.id, 'Update', NEW.version);
END;

CREATE TRIGGER IF NOT EXISTS trg_business_entities_sync_delete
AFTER UPDATE ON business_entities
WHEN NEW.deleted_at IS NOT NULL AND OLD.deleted_at IS NULL
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    VALUES (lower(hex(randomblob(16))), NEW.workspace_id, 'BusinessEntity', NEW.id, 'Delete', NEW.version);
END;

CREATE TRIGGER IF NOT EXISTS trg_parties_sync_insert
AFTER INSERT ON parties
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    VALUES (lower(hex(randomblob(16))), NEW.workspace_id, 'Party', NEW.id, 'Create', NEW.version);
END;

CREATE TRIGGER IF NOT EXISTS trg_parties_sync_update
AFTER UPDATE ON parties
WHEN NEW.deleted_at IS NULL
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    VALUES (lower(hex(randomblob(16))), NEW.workspace_id, 'Party', NEW.id, 'Update', NEW.version);
END;

CREATE TRIGGER IF NOT EXISTS trg_parties_sync_delete
AFTER UPDATE ON parties
WHEN NEW.deleted_at IS NOT NULL AND OLD.deleted_at IS NULL
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    VALUES (lower(hex(randomblob(16))), NEW.workspace_id, 'Party', NEW.id, 'Delete', NEW.version);
END;

CREATE TRIGGER IF NOT EXISTS trg_party_roles_sync_insert
AFTER INSERT ON party_roles
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    SELECT lower(hex(randomblob(16))), p.workspace_id, 'PartyRole', NEW.id, 'Create', NEW.version
    FROM parties p
    WHERE p.id = NEW.party_id;
END;

CREATE TRIGGER IF NOT EXISTS trg_invoices_sync_insert
AFTER INSERT ON invoices
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    VALUES (lower(hex(randomblob(16))), NEW.workspace_id, 'Invoice', NEW.id, 'Create', NEW.version);
END;

CREATE TRIGGER IF NOT EXISTS trg_invoices_sync_update
AFTER UPDATE ON invoices
WHEN NEW.deleted_at IS NULL
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    VALUES (lower(hex(randomblob(16))), NEW.workspace_id, 'Invoice', NEW.id, 'Update', NEW.version);
END;

CREATE TRIGGER IF NOT EXISTS trg_purchase_bills_sync_insert
AFTER INSERT ON purchase_bills
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    VALUES (lower(hex(randomblob(16))), NEW.workspace_id, 'PurchaseBill', NEW.id, 'Create', NEW.version);
END;

CREATE TRIGGER IF NOT EXISTS trg_expenses_sync_insert
AFTER INSERT ON expenses
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    VALUES (lower(hex(randomblob(16))), NEW.workspace_id, 'Expense', NEW.id, 'Create', NEW.version);
END;

CREATE TRIGGER IF NOT EXISTS trg_payments_sync_insert
AFTER INSERT ON payments
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    VALUES (lower(hex(randomblob(16))), NEW.workspace_id, 'Payment', NEW.id, 'Create', NEW.version);
END;

CREATE TRIGGER IF NOT EXISTS trg_documents_sync_insert
AFTER INSERT ON documents
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    VALUES (lower(hex(randomblob(16))), NEW.workspace_id, 'Document', NEW.id, 'Create', NEW.version);
END;

CREATE TRIGGER IF NOT EXISTS trg_tax_ledger_entries_sync_insert
AFTER INSERT ON tax_ledger_entries
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    VALUES (lower(hex(randomblob(16))), NEW.workspace_id, 'TaxLedgerEntry', NEW.id, 'Create', NEW.version);
END;
