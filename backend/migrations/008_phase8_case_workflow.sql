-- Phase 8: Advanced Case Management, Lifecycle, Hearings, Deadlines, Tasks, Timeline, Client CRM & Notifications

ALTER TABLE cases ADD COLUMN IF NOT EXISTS client_id INTEGER;
ALTER TABLE cases ADD COLUMN IF NOT EXISTS priority VARCHAR(20) NOT NULL DEFAULT 'medium';
ALTER TABLE cases ADD COLUMN IF NOT EXISTS closed_at TIMESTAMPTZ;
ALTER TABLE cases ADD COLUMN IF NOT EXISTS archived_at TIMESTAMPTZ;
ALTER TABLE cases ADD COLUMN IF NOT EXISTS is_deleted BOOLEAN NOT NULL DEFAULT FALSE;

CREATE TABLE IF NOT EXISTS client_profiles (
    client_id SERIAL PRIMARY KEY,
    firm_id INTEGER REFERENCES firms(firm_id) ON DELETE SET NULL,
    owner_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    full_name VARCHAR(255) NOT NULL,
    email VARCHAR(255),
    phone VARCHAR(60),
    organization VARCHAR(255),
    communication_preference VARCHAR(40) NOT NULL DEFAULT 'email',
    encrypted_notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS case_client_links (
    link_id SERIAL PRIMARY KEY,
    case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    client_id INTEGER NOT NULL REFERENCES client_profiles(client_id) ON DELETE CASCADE,
    consultation_id INTEGER REFERENCES consultations(consultation_id) ON DELETE SET NULL,
    contact_name VARCHAR(255),
    contact_email VARCHAR(255),
    contact_phone VARCHAR(60),
    communication_preference VARCHAR(40) NOT NULL DEFAULT 'email',
    instructions TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_case_client_link UNIQUE (case_id, client_id)
);

CREATE TABLE IF NOT EXISTS case_status_history (
    history_id SERIAL PRIMARY KEY,
    case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    from_status VARCHAR(50) NOT NULL,
    to_status VARCHAR(50) NOT NULL,
    reason TEXT,
    changed_by INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_case_status_hist_case ON case_status_history (case_id, changed_at);

CREATE TABLE IF NOT EXISTS court_hearings (
    hearing_id SERIAL PRIMARY KEY,
    case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    court_name VARCHAR(255) NOT NULL,
    court_location VARCHAR(255),
    court_case_number VARCHAR(120),
    hearing_date TIMESTAMPTZ NOT NULL,
    date_confirmation_status VARCHAR(30) NOT NULL DEFAULT 'confirmed',
    confirmed_by INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    confirmed_at TIMESTAMPTZ,
    hearing_type VARCHAR(80) NOT NULL DEFAULT 'Arguments',
    purpose TEXT NOT NULL,
    assigned_advocate_id INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    status VARCHAR(40) NOT NULL DEFAULT 'scheduled',
    notes TEXT,
    outcome TEXT,
    next_hearing_date TIMESTAMPTZ,
    next_hearing_confirmation_status VARCHAR(30),
    supporting_doc_ids_json TEXT NOT NULL DEFAULT '[]',
    prep_checklist_json TEXT NOT NULL DEFAULT '[]',
    reminder_sent BOOLEAN NOT NULL DEFAULT FALSE,
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    created_by INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_court_hearings_case_date ON court_hearings (case_id, hearing_date);

CREATE TABLE IF NOT EXISTS case_deadlines (
    deadline_id SERIAL PRIMARY KEY,
    case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    title VARCHAR(255) NOT NULL,
    deadline_type VARCHAR(60) NOT NULL DEFAULT 'filing',
    description TEXT,
    due_at TIMESTAMPTZ NOT NULL,
    assigned_user_id INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    priority VARCHAR(20) NOT NULL DEFAULT 'high',
    status VARCHAR(40) NOT NULL DEFAULT 'pending',
    statutory_source VARCHAR(255),
    requires_lawyer_confirmation BOOLEAN NOT NULL DEFAULT FALSE,
    confirmed_by INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    confirmed_at TIMESTAMPTZ,
    reminder_hours_before INTEGER NOT NULL DEFAULT 24,
    reminder_status VARCHAR(40) NOT NULL DEFAULT 'pending',
    escalation_role VARCHAR(40) NOT NULL DEFAULT 'senior',
    escalated BOOLEAN NOT NULL DEFAULT FALSE,
    completed_at TIMESTAMPTZ,
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    created_by INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_case_deadlines_case_due ON case_deadlines (case_id, due_at);

CREATE TABLE IF NOT EXISTS case_tasks (
    task_id SERIAL PRIMARY KEY,
    case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    title VARCHAR(255) NOT NULL,
    description TEXT,
    instructions TEXT,
    priority VARCHAR(20) NOT NULL DEFAULT 'medium',
    status VARCHAR(40) NOT NULL DEFAULT 'pending',
    assigned_to INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    created_by INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    reviewed_by INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    review_notes TEXT,
    due_at TIMESTAMPTZ,
    attached_doc_ids_json TEXT NOT NULL DEFAULT '[]',
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_case_tasks_case_status ON case_tasks (case_id, status);

CREATE TABLE IF NOT EXISTS case_task_comments (
    comment_id SERIAL PRIMARY KEY,
    task_id INTEGER NOT NULL REFERENCES case_tasks(task_id) ON DELETE CASCADE,
    author_id INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    comment_text TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS case_activities (
    activity_id SERIAL PRIMARY KEY,
    case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    event_type VARCHAR(80) NOT NULL,
    actor_id INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    related_record_type VARCHAR(60),
    related_record_id VARCHAR(80),
    description TEXT NOT NULL,
    visibility VARCHAR(40) NOT NULL DEFAULT 'all_members',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_case_activities_case_created ON case_activities (case_id, created_at);

CREATE TABLE IF NOT EXISTS notifications (
    notification_id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    case_id INTEGER REFERENCES cases(case_id) ON DELETE CASCADE,
    event_type VARCHAR(80) NOT NULL,
    title VARCHAR(255) NOT NULL,
    message TEXT NOT NULL,
    dedup_key VARCHAR(180) UNIQUE,
    delivery_channel VARCHAR(30) NOT NULL DEFAULT 'both',
    delivery_status VARCHAR(30) NOT NULL DEFAULT 'sent',
    failure_reason TEXT,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    read_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_notifications_user_read ON notifications (user_id, is_read, created_at);

CREATE TABLE IF NOT EXISTS notification_preferences (
    preference_id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL UNIQUE REFERENCES users(user_id) ON DELETE CASCADE,
    email_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    in_app_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    hearing_reminders BOOLEAN NOT NULL DEFAULT TRUE,
    deadline_reminders BOOLEAN NOT NULL DEFAULT TRUE,
    task_updates BOOLEAN NOT NULL DEFAULT TRUE,
    approval_alerts BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
