-- Database structure. "IF NOT EXISTS" makes it safe to run at every startup.

CREATE TABLE IF NOT EXISTS students (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT    NOT NULL UNIQUE
);

-- One row per lecture ("class session").
CREATE TABLE IF NOT EXISTS sessions (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    title      TEXT NOT NULL,
    created_at TEXT NOT NULL,
    closed_at  TEXT,           -- NULL while the session is open
    -- 'door': one-time QR (shown as "One-time QR"), 'projector': rotating QR for everyone
    mode       TEXT NOT NULL DEFAULT 'door' CHECK (mode IN ('door', 'projector'))
);

-- One-time QR mode: each QR code is a one-time ticket. Scanning it uses it up,
-- and the screen immediately shows a new one.
-- Times are seconds since 1970 (Unix time), which makes "is it too old?" easy to compute.
CREATE TABLE IF NOT EXISTS qr_tickets (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    token      TEXT    NOT NULL UNIQUE,
    created_at REAL    NOT NULL,
    used_at    REAL,              -- when a phone used it (NULL = not used yet)
    retired_at REAL               -- when it left the screen unused (NULL = still on the screen)
);
-- The index "at most ONE ticket on the screen per lecture" is created in db.py,
-- after older databases have been given the retired_at column.

-- One row per student who checked in to a session.
CREATE TABLE IF NOT EXISTS checkins (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id    INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    student_id    INTEGER NOT NULL REFERENCES students(id),
    device_id     TEXT    NOT NULL,
    checked_in_at TEXT    NOT NULL,
    UNIQUE (session_id, student_id),  -- a student checks in once per session
    UNIQUE (session_id, device_id)    -- a phone checks in only one student per session
);

-- Photo checks: how many people the AI counted in a class photo, compared with
-- the check-ins at that moment. Only the numbers are kept; the photo is never stored.
CREATE TABLE IF NOT EXISTS photo_checks (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id      INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    taken_at        TEXT    NOT NULL,
    people_in_photo INTEGER NOT NULL,
    checked_in      INTEGER NOT NULL,
    verdict         TEXT    NOT NULL CHECK (verdict IN ('ok', 'more_checkins', 'fewer_checkins'))
);

-- ===== Feature 2 & 3: the live class channel =====
-- Who may take part: only phones that checked in to the lecture (device_id).
-- Times here are seconds since 1970 (Unix time), to compute "open for 2 more minutes" easily.

-- Feature 3: on-the-spot polls. One poll is open at a time; it closes by itself.
CREATE TABLE IF NOT EXISTS polls (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    question   TEXT    NOT NULL,
    created_at REAL    NOT NULL,
    closes_at  REAL    NOT NULL           -- set to "now" when the lecturer closes it early
);
CREATE TABLE IF NOT EXISTS poll_options (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    poll_id  INTEGER NOT NULL REFERENCES polls(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    text     TEXT    NOT NULL
);
CREATE TABLE IF NOT EXISTS votes (
    poll_id   INTEGER NOT NULL REFERENCES polls(id) ON DELETE CASCADE,
    option_id INTEGER NOT NULL REFERENCES poll_options(id) ON DELETE CASCADE,
    device_id TEXT    NOT NULL,
    PRIMARY KEY (poll_id, device_id)      -- one vote per phone per poll
);

-- Feature 2: anonymous comments and suggestions (the lecturer never sees who wrote them).
CREATE TABLE IF NOT EXISTS comments (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    text       TEXT    NOT NULL,
    created_at REAL    NOT NULL,
    device_id  TEXT    NOT NULL           -- only to limit spam; never shown
);

-- Feature 2: the "I'm lost" button. One row per phone; pressing again refreshes the time.
-- The lecturer sees HOW MANY pressed recently, never who.
CREATE TABLE IF NOT EXISTS lost_signals (
    session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    device_id  TEXT    NOT NULL,
    pressed_at REAL    NOT NULL,
    PRIMARY KEY (session_id, device_id)
);

-- Feature 4: reports about recorded lectures (from their transcript).
-- The transcript itself is not stored: only the measurements and the AI text.
CREATE TABLE IF NOT EXISTS lecture_reports (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    title        TEXT NOT NULL,
    created_at   TEXT NOT NULL,
    source_name  TEXT NOT NULL,
    metrics_json TEXT NOT NULL,
    ai_json      TEXT,            -- NULL when no AI key is set (or the call failed)
    ai_error     TEXT,
    ai_model     TEXT
);

-- Feature 5: the class's submissions (from the lecturer's list of repository links),
-- measured once so each review can be compared with the class.
CREATE TABLE IF NOT EXISTS class_repos (
    repo_key    TEXT PRIMARY KEY,   -- "owner/name", lower case
    url         TEXT NOT NULL,
    fetched_at  REAL NOT NULL,
    stats_json  TEXT,               -- RepoStats; NULL if it could not be downloaded
    sketch_json TEXT,               -- code fingerprint (bottom-k sketch)
    error       TEXT
);

-- Feature 5: reviews already made (reused for an hour; also limits AI cost per person).
CREATE TABLE IF NOT EXISTS homework_reviews (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    repo_key    TEXT NOT NULL,
    requester   TEXT NOT NULL,      -- a phone/browser id or "lecturer", never a name
    created_at  REAL NOT NULL,
    result_json TEXT NOT NULL
);
