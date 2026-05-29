PRAGMA foreign_keys = ON;

ALTER TABLE invoice_line_items
ADD COLUMN show_quantity INTEGER NOT NULL DEFAULT 1 CHECK (show_quantity IN (0, 1));

INSERT OR IGNORE INTO schema_migrations (version) VALUES ('0003_optional_invoice_line_quantities');
