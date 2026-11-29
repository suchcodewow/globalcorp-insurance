--liquibase formatted sql

--changeset globalcorp:001-customers
--comment: One row per username the first time any insurance endpoint sees it.
CREATE TABLE customers (
    username   VARCHAR(64) PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
--rollback DROP TABLE customers;

--changeset globalcorp:001-policies
CREATE TABLE policies (
    id              UUID          PRIMARY KEY,
    username        VARCHAR(64)   NOT NULL REFERENCES customers (username),
    policy_type     VARCHAR(16)   NOT NULL CHECK (policy_type IN ('AUTO', 'HOME', 'RENTERS', 'LIFE', 'PET')),
    policy_number   VARCHAR(20)   NOT NULL,
    insured_item    VARCHAR(200)  NOT NULL,
    monthly_premium NUMERIC(12,2) NOT NULL,
    coverage_amount NUMERIC(14,2) NOT NULL,
    deductible      NUMERIC(12,2) NOT NULL,
    status          VARCHAR(20)   NOT NULL CHECK (status IN ('ACTIVE', 'PENDING_RENEWAL', 'LAPSED')),
    effective_date  DATE          NOT NULL,
    expiration_date DATE          NOT NULL,
    sort_order      INT           NOT NULL
);
CREATE INDEX ix_policies_username ON policies (username, sort_order);
--rollback DROP TABLE policies;

--changeset globalcorp:001-claims
--comment: seq preserves insertion order for "newest first" within the same filed date.
CREATE TABLE claims (
    seq          BIGINT        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id           UUID          NOT NULL UNIQUE,
    policy_id    UUID          NOT NULL REFERENCES policies (id),
    username     VARCHAR(64)   NOT NULL,
    claim_number VARCHAR(20)   NOT NULL,
    filed_date   DATE          NOT NULL,
    description  VARCHAR(500)  NOT NULL,
    amount       NUMERIC(14,2) NOT NULL CHECK (amount > 0),
    status       VARCHAR(20)   NOT NULL CHECK (status IN ('SUBMITTED', 'IN_REVIEW', 'APPROVED', 'PAID', 'DENIED')),
    CONSTRAINT ux_claims_user_number UNIQUE (username, claim_number)
);
CREATE INDEX ix_claims_user_date ON claims (username, filed_date DESC, seq DESC);
--rollback DROP TABLE claims;
