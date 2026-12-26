-- PostgreSQL runs this once, when the database volume is empty.
CREATE TABLE transactions (
    id         UUID PRIMARY KEY,
    user_id    VARCHAR(50)    NOT NULL,
    amount     NUMERIC(14, 2) NOT NULL,
    location   VARCHAR(100)   NOT NULL,
    timestamp  TIMESTAMPTZ    NOT NULL,
    is_fraud   BOOLEAN        NOT NULL,
    reasons    TEXT           NOT NULL
);

CREATE INDEX transactions_user_time ON transactions (user_id, timestamp DESC);
CREATE INDEX transactions_fraud_time ON transactions (timestamp DESC) WHERE is_fraud;
