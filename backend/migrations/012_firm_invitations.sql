-- Module 5 Extension: Firm Invitations for Unregistered Lawyers

CREATE TABLE IF NOT EXISTS firm_invitations (
    invitation_id SERIAL PRIMARY KEY,
    firm_id INTEGER NOT NULL REFERENCES firms(firm_id) ON DELETE CASCADE,
    email VARCHAR(255) NOT NULL,
    role_in_firm VARCHAR(80) NOT NULL DEFAULT 'junior_advocate',
    permissions_json TEXT NOT NULL DEFAULT '{"can_create_cases": true, "can_manage_team": false, "can_approve_drafts": false, "can_view_all_cases": false}',
    invited_by INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    status VARCHAR(30) NOT NULL DEFAULT 'pending',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    accepted_at TIMESTAMPTZ,
    CONSTRAINT uq_firm_invite_email UNIQUE (firm_id, email)
);
CREATE INDEX IF NOT EXISTS ix_firm_invitations_email_status ON firm_invitations (email, status);
