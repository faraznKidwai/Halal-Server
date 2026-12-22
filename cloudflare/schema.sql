CREATE TABLE IF NOT EXISTS companies (
    symbol TEXT PRIMARY KEY,
    company_name TEXT NOT NULL,
    classification TEXT NOT NULL CHECK(classification IN ('halal', 'haram')),
    reason TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_companies_classification ON companies(classification);
