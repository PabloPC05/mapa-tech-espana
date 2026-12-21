-- Versión 2. El proceso de migración abre y cierra la transacción.
CREATE TABLE universities(id TEXT PRIMARY KEY NOT NULL,name TEXT NOT NULL,website TEXT);
CREATE TABLE municipalities(id TEXT PRIMARY KEY NOT NULL,name TEXT NOT NULL,province TEXT NOT NULL,
    region TEXT NOT NULL,longitude REAL,latitude REAL);
CREATE TABLE venues(
    id TEXT PRIMARY KEY NOT NULL,municipality_id TEXT NOT NULL REFERENCES municipalities,
    name TEXT NOT NULL,normalized_name TEXT NOT NULL,address TEXT,longitude REAL,latitude REAL,
    source_url TEXT NOT NULL,verified_at TEXT,
    CHECK((longitude IS NULL)=(latitude IS NULL)), CHECK(longitude BETWEEN -180 AND 180 AND latitude BETWEEN -90 AND 90),
    UNIQUE(municipality_id,normalized_name,address));

CREATE TABLE organizations(
    id TEXT PRIMARY KEY NOT NULL,name TEXT NOT NULL,kind TEXT NOT NULL,
    university_id TEXT REFERENCES universities,parent_id TEXT REFERENCES organizations,
    municipality_id TEXT REFERENCES municipalities,website TEXT,last_activity_at TEXT,
    activity_state TEXT NOT NULL DEFAULT 'unknown' CHECK(activity_state IN ('unknown','active','dormant')),
    source_url TEXT NOT NULL,checked_at TEXT,verified_at TEXT,
    status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('active','pending','quarantine','archived')),
    status_reason TEXT,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,next_check_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK(parent_id IS NOT id),CHECK(status!='active' OR activity_state!='dormant'));
CREATE INDEX organizations_due ON organizations(status,next_check_at);

CREATE TABLE organization_channels(
    id TEXT PRIMARY KEY NOT NULL,organization_id TEXT NOT NULL REFERENCES organizations,
    kind TEXT NOT NULL CHECK(kind IN ('website','luma','eventbrite','meetup','ical','github','instagram')),
    url TEXT NOT NULL,adapter TEXT,source_url TEXT NOT NULL,verified_at TEXT,
    enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)), next_check_at TEXT,last_ok TEXT,
    failures INTEGER NOT NULL DEFAULT 0,etag TEXT,CHECK(enabled=0 OR verified_at IS NOT NULL),
    UNIQUE(organization_id,kind,url));

DROP VIEW IF EXISTS event_details;
DROP INDEX IF EXISTS by_due;
ALTER TABLE events RENAME TO events_v0;
CREATE TABLE events(
    id TEXT PRIMARY KEY NOT NULL,category TEXT NOT NULL,
    state TEXT NOT NULL CHECK(state IN ('pending','confirmed','past','postponed','cancelled','excluded','missing')),
    start TEXT,end TEXT,payload TEXT NOT NULL CHECK(json_valid(payload)),
    checked TEXT,due TEXT NOT NULL,failures INTEGER NOT NULL DEFAULT 0,error TEXT,
    name TEXT GENERATED ALWAYS AS (json_extract(payload,'$.name')) NOT NULL,
    source_url TEXT GENERATED ALWAYS AS (json_extract(payload,'$.url')) NOT NULL,
    checked_at TEXT GENERATED ALWAYS AS (checked),next_check_at TEXT GENERATED ALWAYS AS (due),
    verified_at TEXT,status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('active','pending','quarantine','archived')),
    status_reason TEXT,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    organization_id TEXT REFERENCES organizations,
    organizer_label TEXT GENERATED ALWAYS AS (json_extract(payload,'$.organizer')),
    eligibility TEXT CHECK(eligibility IN ('organizer','audience','both')),series_id TEXT,
    event_state TEXT GENERATED ALWAYS AS (CASE WHEN state='pending' THEN 'unconfirmed'
        WHEN state IN ('excluded','missing') THEN NULL ELSE state END),
    start_date TEXT GENERATED ALWAYS AS (start),end_date TEXT GENERATED ALWAYS AS (end),
    start_at TEXT GENERATED ALWAYS AS (json_extract(payload,'$.startAt')),
    end_at TEXT GENERATED ALWAYS AS (json_extract(payload,'$.endAt')),
    timezone TEXT,modality TEXT,venue_id TEXT REFERENCES venues,municipality_id TEXT REFERENCES municipalities,
    registration_url TEXT GENERATED ALWAYS AS (json_extract(payload,'$.registration.url')),
    registration_opens TEXT GENERATED ALWAYS AS (json_extract(payload,'$.registration.opens')),
    registration_closes TEXT GENERATED ALWAYS AS (json_extract(payload,'$.registration.closes')),
    registration_status TEXT GENERATED ALWAYS AS (json_extract(payload,'$.registration.status')),
    CHECK(end IS NULL OR (start IS NOT NULL AND end>=start)),
    CHECK(registration_closes IS NULL OR registration_opens IS NULL OR registration_closes>=registration_opens),
    CHECK(status!='active' OR (eligibility IS NOT NULL)));
INSERT INTO events(id,category,state,start,end,payload,checked,due,failures,error,status,status_reason)
SELECT id,category,state,start,end,payload,checked,due,failures,error,
    CASE WHEN state IN ('past','cancelled','excluded','missing') THEN 'archived' ELSE 'quarantine' END,
    CASE WHEN state IN ('past','cancelled','excluded','missing') THEN state ELSE 'student_review' END
FROM events_v0;
DROP TABLE events_v0;
CREATE INDEX events_due ON events(status,next_check_at);
CREATE INDEX events_date ON events(start_date,municipality_id);
CREATE INDEX events_org ON events(organization_id);

CREATE TABLE startups(
    id TEXT PRIMARY KEY NOT NULL,name TEXT NOT NULL,university_id TEXT REFERENCES universities,
    program_or_hackathon TEXT,origin_event_id TEXT REFERENCES events,founded_on TEXT,
    founder_basis TEXT NOT NULL DEFAULT 'unknown' CHECK(founder_basis IN ('student','recent_graduate','unknown')),
    stage TEXT CHECK(stage IN ('proyecto','pre-seed','constituida')),website TEXT,
    last_confirmed_at TEXT,http_strikes INTEGER NOT NULL DEFAULT 0 CHECK(http_strikes>=0),reconfirm_due_at TEXT,
    source_url TEXT NOT NULL,checked_at TEXT,verified_at TEXT,
    status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('active','pending','quarantine','archived')),
    status_reason TEXT,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,next_check_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK(status!='active' OR (stage IS NOT NULL AND founder_basis!='unknown' AND
        coalesce(university_id,origin_event_id,nullif(trim(program_or_hackathon),'')) IS NOT NULL)));
CREATE INDEX startups_due ON startups(status,next_check_at);

CREATE TABLE event_organizations(event_id TEXT NOT NULL REFERENCES events,
    organization_id TEXT NOT NULL REFERENCES organizations,role TEXT NOT NULL,
    PRIMARY KEY(event_id,organization_id,role));
CREATE TABLE startup_organizations(startup_id TEXT NOT NULL REFERENCES startups,
    organization_id TEXT NOT NULL REFERENCES organizations,role TEXT NOT NULL,
    PRIMARY KEY(startup_id,organization_id,role));
CREATE TABLE source_records(
    source_id TEXT NOT NULL REFERENCES sources,external_id TEXT NOT NULL,occurrence_key TEXT NOT NULL,
    organization_id TEXT REFERENCES organizations,event_id TEXT REFERENCES events,startup_id TEXT REFERENCES startups,
    url TEXT NOT NULL,last_seen_at TEXT,missing_since TEXT,
    CHECK((organization_id IS NOT NULL)+(event_id IS NOT NULL)+(startup_id IS NOT NULL)=1),
    PRIMARY KEY(source_id,external_id,occurrence_key));

CREATE TABLE evidence(
    id INTEGER PRIMARY KEY,organization_id TEXT REFERENCES organizations,event_id TEXT REFERENCES events,
    startup_id TEXT REFERENCES startups,field_path TEXT NOT NULL,value_json TEXT NOT NULL CHECK(json_valid(value_json)),
    source_url TEXT NOT NULL,fetched_at TEXT NOT NULL,document_sha256 TEXT NOT NULL CHECK(length(document_sha256)=64),
    method TEXT NOT NULL CHECK(method IN ('structured','literal')),quote TEXT,selector TEXT,
    CHECK((organization_id IS NOT NULL)+(event_id IS NOT NULL)+(startup_id IS NOT NULL)=1),
    CHECK(CASE WHEN method='structured' THEN coalesce(length(trim(selector)),0)>0
        ELSE coalesce(length(trim(quote)),0)>0 END));
CREATE TABLE revisions(
    id INTEGER PRIMARY KEY,organization_id TEXT REFERENCES organizations,event_id TEXT REFERENCES events,
    startup_id TEXT REFERENCES startups,changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status TEXT NOT NULL CHECK(status IN ('active','pending','quarantine','archived')),
    reason TEXT NOT NULL,actor TEXT NOT NULL,payload TEXT NOT NULL CHECK(json_valid(payload)),
    CHECK((organization_id IS NOT NULL)+(event_id IS NOT NULL)+(startup_id IS NOT NULL)=1));
CREATE TABLE revision_evidence(revision_id INTEGER REFERENCES revisions,evidence_id INTEGER REFERENCES evidence,
    PRIMARY KEY(revision_id,evidence_id));
CREATE TRIGGER revision_immutable BEFORE UPDATE ON revisions BEGIN SELECT RAISE(ABORT,'revision inmutable'); END;
CREATE TRIGGER revision_retained BEFORE DELETE ON revisions BEGIN SELECT RAISE(ABORT,'revision inmutable'); END;
CREATE TABLE extraction_cache(digest TEXT NOT NULL,task TEXT NOT NULL,result_json TEXT,error TEXT,
    version TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(digest,task));
CREATE TABLE submissions(id TEXT PRIMARY KEY NOT NULL,url TEXT NOT NULL,kind TEXT,
    status TEXT NOT NULL DEFAULT 'quarantine',draft_json TEXT,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE confirmations(token_hash TEXT PRIMARY KEY NOT NULL,startup_id TEXT NOT NULL REFERENCES startups,
    email TEXT NOT NULL,sent_at TEXT,expires_at TEXT NOT NULL,consumed_at TEXT);

-- No inferir una verificación de los datos históricos.
INSERT INTO revisions(event_id,changed_at,status,reason,actor,payload)
SELECT h.id,h.changed,'archived','legacy:'||h.revision,'migration',h.payload
FROM history h JOIN events e ON e.id=h.id ORDER BY h.revision;
INSERT INTO source_records(source_id,external_id,occurrence_key,event_id,url,missing_since)
SELECT se.source_id,coalesce(json_extract(e.payload,'$.sourceId'),e.id),e.id,e.id,e.source_url,se.missing_since
FROM source_events se JOIN events e ON e.id=se.event_id JOIN sources s ON s.source_id=se.source_id;
UPDATE events SET created_at=coalesce((SELECT min(changed) FROM history WHERE history.id=events.id),created_at),
                  updated_at=coalesce((SELECT max(changed) FROM history WHERE history.id=events.id),updated_at);
UPDATE events SET status='archived',status_reason='retired_source'
WHERE json_extract(payload,'$.source_id') IN ('ciemat','ifca-csic','ific-uv','sincrotron-alba','uniovi-indico','rediris')
AND status='quarantine';
CREATE TRIGGER evidence_immutable BEFORE UPDATE ON evidence BEGIN SELECT RAISE(ABORT,'evidencia inmutable'); END;
CREATE TRIGGER event_retire AFTER UPDATE OF state ON events
WHEN NEW.state IN ('past','cancelled','excluded','missing') AND NEW.status!='archived'
BEGIN UPDATE events SET status='archived',status_reason=NEW.state WHERE id=NEW.id; END;

CREATE TABLE legacy_venues(event_id TEXT NOT NULL,start_date TEXT NOT NULL,source_file TEXT NOT NULL,
    details TEXT NOT NULL CHECK(json_valid(details)),PRIMARY KEY(event_id,start_date));
CREATE INDEX review_by_event ON revisions(event_id,status);
CREATE INDEX proofs_by_event ON evidence(event_id,field_path);
CREATE TRIGGER evidence_event_organizer AFTER UPDATE ON events
WHEN NEW.status='active' AND NEW.eligibility IN ('organizer','both')
AND NOT EXISTS (SELECT 1 FROM organizations WHERE id=NEW.organization_id AND status='active')
BEGIN SELECT RAISE(ABORT,'Organizador no acreditado'); END;
CREATE TRIGGER revision_insert AFTER INSERT ON events
BEGIN
    INSERT INTO revisions(event_id,status,reason,actor,payload)
        VALUES(NEW.id,NEW.status,'created','catalog',NEW.payload);
END;
CREATE TRIGGER revision_update AFTER UPDATE ON events
WHEN OLD.payload!=NEW.payload OR OLD.status!=NEW.status
BEGIN
    INSERT INTO revisions(event_id,status,reason,actor,payload)
        VALUES(NEW.id,NEW.status,coalesce(NEW.status_reason,'updated'),'catalog',NEW.payload);
END;
