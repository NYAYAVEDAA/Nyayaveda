-- Phase 9: Lawyer-Client Communication, Availability, Secure Messaging, Document Sharing & Consultation History

ALTER TABLE consultations ADD COLUMN IF NOT EXISTS duration_minutes INTEGER NOT NULL DEFAULT 30;
ALTER TABLE consultations ADD COLUMN IF NOT EXISTS timezone VARCHAR(64) NOT NULL DEFAULT 'Asia/Kolkata';
ALTER TABLE consultations ADD COLUMN IF NOT EXISTS case_id INTEGER REFERENCES cases(case_id) ON DELETE SET NULL;
ALTER TABLE consultations ADD COLUMN IF NOT EXISTS assigned_lawyer_id INTEGER REFERENCES users(user_id) ON DELETE SET NULL;
ALTER TABLE consultations ADD COLUMN IF NOT EXISTS cancellation_reason TEXT;
ALTER TABLE consultations ADD COLUMN IF NOT EXISTS reschedule_count INTEGER NOT NULL DEFAULT 0;
ALTER TABLE consultations ADD COLUMN IF NOT EXISTS ai_summary_json TEXT;

CREATE TABLE IF NOT EXISTS lawyer_availabilities (
    availability_id SERIAL PRIMARY KEY,
    lawyer_id INTEGER NOT NULL REFERENCES lawyer_profiles(lawyer_id) ON DELETE CASCADE,
    day_of_week INTEGER NOT NULL,
    start_time VARCHAR(10) NOT NULL,
    end_time VARCHAR(10) NOT NULL,
    slot_duration_minutes INTEGER NOT NULL DEFAULT 30,
    timezone VARCHAR(64) NOT NULL DEFAULT 'Asia/Kolkata',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_lawyer_avail_window UNIQUE (lawyer_id, day_of_week, start_time, end_time)
);

CREATE TABLE IF NOT EXISTS lawyer_blackout_dates (
    blackout_id SERIAL PRIMARY KEY,
    lawyer_id INTEGER NOT NULL REFERENCES lawyer_profiles(lawyer_id) ON DELETE CASCADE,
    unavailable_date VARCHAR(20) NOT NULL,
    reason VARCHAR(255),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_lawyer_blackout_date UNIQUE (lawyer_id, unavailable_date)
);

CREATE TABLE IF NOT EXISTS consultation_documents (
    consult_doc_id SERIAL PRIMARY KEY,
    consultation_id INTEGER NOT NULL REFERENCES consultations(consultation_id) ON DELETE CASCADE,
    case_id INTEGER REFERENCES cases(case_id) ON DELETE SET NULL,
    linked_case_doc_id INTEGER REFERENCES documents(document_id) ON DELETE SET NULL,
    uploaded_by INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    file_name VARCHAR(255) NOT NULL,
    encrypted_storage_path TEXT,
    content_sha256 VARCHAR(64),
    client_can_view BOOLEAN NOT NULL DEFAULT TRUE,
    lawyer_can_view BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS consultation_messages (
    message_id SERIAL PRIMARY KEY,
    consultation_id INTEGER NOT NULL REFERENCES consultations(consultation_id) ON DELETE CASCADE,
    case_id INTEGER REFERENCES cases(case_id) ON DELETE SET NULL,
    sender_id INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    recipient_id INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    encrypted_body TEXT NOT NULL,
    attachment_id INTEGER REFERENCES consultation_documents(consult_doc_id) ON DELETE SET NULL,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    read_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_consult_msg_conv_created ON consultation_messages (consultation_id, created_at);

CREATE TABLE IF NOT EXISTS consultation_history (
    history_id SERIAL PRIMARY KEY,
    consultation_id INTEGER NOT NULL REFERENCES consultations(consultation_id) ON DELETE CASCADE,
    action VARCHAR(80) NOT NULL,
    from_status VARCHAR(40) NOT NULL,
    to_status VARCHAR(40) NOT NULL,
    actor_id INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    notes TEXT,
    scheduled_date TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
