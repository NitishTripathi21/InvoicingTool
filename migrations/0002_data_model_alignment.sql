PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY,
    local_id TEXT NOT NULL UNIQUE,
    remote_id TEXT UNIQUE,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    business_entity_id TEXT REFERENCES business_entities(id) ON DELETE SET NULL,
    party_id TEXT REFERENCES parties(id) ON DELETE SET NULL,
    code TEXT,
    name TEXT NOT NULL,
    description TEXT,
    start_date TEXT,
    end_date TEXT,
    status TEXT NOT NULL DEFAULT 'Active' CHECK (status IN ('Active', 'Inactive', 'Completed', 'Archived')),
    sync_status TEXT NOT NULL DEFAULT 'PendingCreate' CHECK (sync_status IN ('Synced', 'PendingCreate', 'PendingUpdate', 'PendingDelete', 'Conflict', 'Failed')),
    last_synced_at TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    deleted_at TEXT,
    created_by_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (end_date IS NULL OR start_date IS NULL OR end_date >= start_date)
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_projects_unique_code
ON projects (workspace_id, code)
WHERE code IS NOT NULL AND deleted_at IS NULL;

CREATE INDEX IF NOT EXISTS idx_projects_workspace_name ON projects (workspace_id, name);
CREATE INDEX IF NOT EXISTS idx_projects_business_entity ON projects (business_entity_id, status);
CREATE INDEX IF NOT EXISTS idx_projects_party ON projects (party_id, status);

ALTER TABLE invoices ADD COLUMN project_id TEXT REFERENCES projects(id) ON DELETE SET NULL;
ALTER TABLE purchase_bills ADD COLUMN project_id TEXT REFERENCES projects(id) ON DELETE SET NULL;
ALTER TABLE expenses ADD COLUMN project_id TEXT REFERENCES projects(id) ON DELETE SET NULL;
ALTER TABLE payments ADD COLUMN project_id TEXT REFERENCES projects(id) ON DELETE SET NULL;
ALTER TABLE recurring_rules ADD COLUMN project_id TEXT REFERENCES projects(id) ON DELETE SET NULL;
ALTER TABLE report_runs ADD COLUMN project_id TEXT REFERENCES projects(id) ON DELETE SET NULL;

CREATE INDEX IF NOT EXISTS idx_invoices_project ON invoices (workspace_id, project_id, invoice_date);
CREATE INDEX IF NOT EXISTS idx_purchase_bills_project ON purchase_bills (workspace_id, project_id, bill_date);
CREATE INDEX IF NOT EXISTS idx_expenses_project ON expenses (workspace_id, project_id, expense_date);
CREATE INDEX IF NOT EXISTS idx_payments_project ON payments (workspace_id, project_id, payment_date);
CREATE INDEX IF NOT EXISTS idx_recurring_rules_project ON recurring_rules (workspace_id, project_id, status);
CREATE INDEX IF NOT EXISTS idx_report_runs_project ON report_runs (workspace_id, project_id, created_at);

CREATE TRIGGER IF NOT EXISTS trg_projects_search_insert
AFTER INSERT ON projects
WHEN NEW.deleted_at IS NULL
BEGIN
    INSERT INTO universal_search (workspace_id, object_type, object_id, title, body)
    VALUES (NEW.workspace_id, 'Project', NEW.id, COALESCE(NEW.code || ' - ', '') || NEW.name, COALESCE(NEW.description, '') || ' ' || COALESCE(NEW.code, ''));
END;

CREATE TRIGGER IF NOT EXISTS trg_projects_search_update
AFTER UPDATE ON projects
BEGIN
    DELETE FROM universal_search WHERE object_type = 'Project' AND object_id = OLD.id;
    INSERT INTO universal_search (workspace_id, object_type, object_id, title, body)
    SELECT NEW.workspace_id, 'Project', NEW.id, COALESCE(NEW.code || ' - ', '') || NEW.name, COALESCE(NEW.description, '') || ' ' || COALESCE(NEW.code, '')
    WHERE NEW.deleted_at IS NULL;
END;

CREATE TRIGGER IF NOT EXISTS trg_projects_sync_insert
AFTER INSERT ON projects
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    VALUES (lower(hex(randomblob(16))), NEW.workspace_id, 'Project', NEW.id, 'Create', NEW.version);
END;

CREATE TRIGGER IF NOT EXISTS trg_projects_sync_update
AFTER UPDATE ON projects
WHEN NEW.deleted_at IS NULL
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    VALUES (lower(hex(randomblob(16))), NEW.workspace_id, 'Project', NEW.id, 'Update', NEW.version);
END;

CREATE TRIGGER IF NOT EXISTS trg_projects_sync_delete
AFTER UPDATE ON projects
WHEN NEW.deleted_at IS NOT NULL AND OLD.deleted_at IS NULL
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    VALUES (lower(hex(randomblob(16))), NEW.workspace_id, 'Project', NEW.id, 'Delete', NEW.version);
END;

CREATE TRIGGER IF NOT EXISTS trg_workspaces_sync_insert
AFTER INSERT ON workspaces
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    VALUES (lower(hex(randomblob(16))), NEW.id, 'Workspace', NEW.id, 'Create', NEW.version);
END;

CREATE TRIGGER IF NOT EXISTS trg_users_sync_insert
AFTER INSERT ON users
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    SELECT lower(hex(randomblob(16))), uwr.workspace_id, 'User', NEW.id, 'Create', NEW.version
    FROM user_workspace_roles uwr
    WHERE uwr.user_id = NEW.id;
END;

CREATE TRIGGER IF NOT EXISTS trg_user_workspace_roles_sync_insert
AFTER INSERT ON user_workspace_roles
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    VALUES (lower(hex(randomblob(16))), NEW.workspace_id, 'UserWorkspaceRole', NEW.id, 'Create', NEW.version);

    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    SELECT lower(hex(randomblob(16))), NEW.workspace_id, 'User', u.id, 'Create', u.version
    FROM users u
    WHERE u.id = NEW.user_id;
END;

CREATE TRIGGER IF NOT EXISTS trg_payment_terms_sync_insert
AFTER INSERT ON payment_terms
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    VALUES (lower(hex(randomblob(16))), NEW.workspace_id, 'PaymentTerm', NEW.id, 'Create', NEW.version);
END;

CREATE TRIGGER IF NOT EXISTS trg_addresses_sync_insert
AFTER INSERT ON addresses
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    VALUES (lower(hex(randomblob(16))), NEW.workspace_id, 'Address', NEW.id, 'Create', NEW.version);
END;

CREATE TRIGGER IF NOT EXISTS trg_contact_persons_sync_insert
AFTER INSERT ON contact_persons
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    VALUES (lower(hex(randomblob(16))), NEW.workspace_id, 'ContactPerson', NEW.id, 'Create', NEW.version);
END;

CREATE TRIGGER IF NOT EXISTS trg_bank_accounts_sync_insert
AFTER INSERT ON bank_accounts
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    VALUES (lower(hex(randomblob(16))), NEW.workspace_id, 'BankAccount', NEW.id, 'Create', NEW.version);
END;

CREATE TRIGGER IF NOT EXISTS trg_categories_sync_insert
AFTER INSERT ON categories
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    VALUES (lower(hex(randomblob(16))), NEW.workspace_id, 'Category', NEW.id, 'Create', NEW.version);
END;

CREATE TRIGGER IF NOT EXISTS trg_tax_rates_sync_insert
AFTER INSERT ON tax_rates
WHEN NEW.workspace_id IS NOT NULL
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    VALUES (lower(hex(randomblob(16))), NEW.workspace_id, 'TaxRate', NEW.id, 'Create', NEW.version);
END;

CREATE TRIGGER IF NOT EXISTS trg_items_sync_insert
AFTER INSERT ON items
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    VALUES (lower(hex(randomblob(16))), NEW.workspace_id, 'Item', NEW.id, 'Create', NEW.version);
END;

CREATE TRIGGER IF NOT EXISTS trg_templates_sync_insert
AFTER INSERT ON templates
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    VALUES (lower(hex(randomblob(16))), NEW.workspace_id, 'Template', NEW.id, 'Create', NEW.version);
END;

CREATE TRIGGER IF NOT EXISTS trg_invoice_series_sync_insert
AFTER INSERT ON invoice_series
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    SELECT lower(hex(randomblob(16))), be.workspace_id, 'InvoiceSeries', NEW.id, 'Create', NEW.version
    FROM business_entities be
    WHERE be.id = NEW.business_entity_id;
END;

CREATE TRIGGER IF NOT EXISTS trg_invoice_party_snapshots_sync_insert
AFTER INSERT ON invoice_party_snapshots
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    SELECT lower(hex(randomblob(16))), i.workspace_id, 'InvoicePartySnapshot', NEW.id, 'Create', NEW.version
    FROM invoices i
    WHERE i.id = NEW.invoice_id;
END;

CREATE TRIGGER IF NOT EXISTS trg_invoice_tax_snapshots_sync_insert
AFTER INSERT ON invoice_tax_snapshots
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    SELECT lower(hex(randomblob(16))), i.workspace_id, 'InvoiceTaxSnapshot', NEW.id, 'Create', NEW.version
    FROM invoices i
    WHERE i.id = NEW.invoice_id;
END;

CREATE TRIGGER IF NOT EXISTS trg_invoice_template_snapshots_sync_insert
AFTER INSERT ON invoice_template_snapshots
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    SELECT lower(hex(randomblob(16))), i.workspace_id, 'InvoiceTemplateSnapshot', NEW.id, 'Create', NEW.version
    FROM invoices i
    WHERE i.id = NEW.invoice_id;
END;

CREATE TRIGGER IF NOT EXISTS trg_invoice_bank_snapshots_sync_insert
AFTER INSERT ON invoice_bank_snapshots
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    SELECT lower(hex(randomblob(16))), i.workspace_id, 'InvoiceBankSnapshot', NEW.id, 'Create', NEW.version
    FROM invoices i
    WHERE i.id = NEW.invoice_id;
END;

CREATE TRIGGER IF NOT EXISTS trg_invoice_line_items_sync_insert
AFTER INSERT ON invoice_line_items
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    SELECT lower(hex(randomblob(16))), i.workspace_id, 'InvoiceLineItem', NEW.id, 'Create', NEW.version
    FROM invoices i
    WHERE i.id = NEW.invoice_id;
END;

CREATE TRIGGER IF NOT EXISTS trg_purchase_bill_line_items_sync_insert
AFTER INSERT ON purchase_bill_line_items
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    SELECT lower(hex(randomblob(16))), pb.workspace_id, 'PurchaseBillLineItem', NEW.id, 'Create', NEW.version
    FROM purchase_bills pb
    WHERE pb.id = NEW.purchase_bill_id;
END;

CREATE TRIGGER IF NOT EXISTS trg_payment_allocations_sync_insert
AFTER INSERT ON payment_allocations
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    SELECT lower(hex(randomblob(16))), p.workspace_id, 'PaymentAllocation', NEW.id, 'Create', NEW.version
    FROM payments p
    WHERE p.id = NEW.payment_id;
END;

CREATE TRIGGER IF NOT EXISTS trg_gst_filings_sync_insert
AFTER INSERT ON gst_filings
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    VALUES (lower(hex(randomblob(16))), NEW.workspace_id, 'GSTFiling', NEW.id, 'Create', NEW.version);
END;

CREATE TRIGGER IF NOT EXISTS trg_report_runs_sync_insert
AFTER INSERT ON report_runs
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    VALUES (lower(hex(randomblob(16))), NEW.workspace_id, 'ReportRun', NEW.id, 'Create', NEW.version);
END;

CREATE TRIGGER IF NOT EXISTS trg_recurring_rules_sync_insert
AFTER INSERT ON recurring_rules
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    VALUES (lower(hex(randomblob(16))), NEW.workspace_id, 'RecurringRule', NEW.id, 'Create', NEW.version);
END;

CREATE TRIGGER IF NOT EXISTS trg_reminders_sync_insert
AFTER INSERT ON reminders
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    VALUES (lower(hex(randomblob(16))), NEW.workspace_id, 'Reminder', NEW.id, 'Create', NEW.version);
END;

CREATE TRIGGER IF NOT EXISTS trg_app_settings_sync_insert
AFTER INSERT ON app_settings
BEGIN
    INSERT INTO sync_outbox (id, workspace_id, object_type, object_id, operation, object_version)
    VALUES (lower(hex(randomblob(16))), NEW.workspace_id, 'AppSetting', NEW.id, 'Create', NEW.version);
END;

INSERT OR IGNORE INTO schema_migrations (version) VALUES ('0002_data_model_alignment');
