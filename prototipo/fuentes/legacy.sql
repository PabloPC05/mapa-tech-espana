CREATE TABLE IF NOT EXISTS events(
  id TEXT PRIMARY KEY, category TEXT NOT NULL, state TEXT NOT NULL,
  start TEXT, end TEXT, payload TEXT NOT NULL, checked TEXT,
  due TEXT NOT NULL, failures INTEGER NOT NULL DEFAULT 0, error TEXT);
CREATE INDEX IF NOT EXISTS by_due ON events(category,due);
CREATE VIEW IF NOT EXISTS event_details AS SELECT id,category,state,start,end,checked,
  json_extract(payload,'$.name') AS name,json_extract(payload,'$.expected') AS expected,
  json_extract(payload,'$.organizer') AS organizer,json_extract(payload,'$.city') AS city,
  json_extract(payload,'$.place.venue') AS venue,json_extract(payload,'$.place.address') AS address,
  json_extract(payload,'$.place.postalCode') AS postal_code,json_extract(payload,'$.place.point') AS venue_point,
  json_extract(payload,'$.coords') AS city_point,json_extract(payload,'$.place.source') AS venue_source,
  json_extract(payload,'$.registration.opens') AS registration_opens,
  json_extract(payload,'$.registration.closes') AS registration_closes,
  json_extract(payload,'$.registration.opensLabel') AS opens_note,
  json_extract(payload,'$.registration.closesLabel') AS closes_note,
  json_extract(payload,'$.registration.status') AS registration_status,
  json_extract(payload,'$.registration.url') AS registration_url,
  json_extract(payload,'$.registration.source') AS registration_source,
  json_extract(payload,'$.sponsors') AS sponsors,json_extract(payload,'$.url') AS event_url
  FROM events;
CREATE TABLE IF NOT EXISTS history(
  revision INTEGER PRIMARY KEY, id TEXT NOT NULL, changed TEXT NOT NULL, payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS initial_news(id TEXT PRIMARY KEY, labels TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS revisions_by_event ON history(id,revision);
CREATE TABLE IF NOT EXISTS seeds(id TEXT PRIMARY KEY, original TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS partial_runs(source_id TEXT PRIMARY KEY, runs INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS sources(
  source_id TEXT PRIMARY KEY, kind TEXT NOT NULL, url TEXT NOT NULL,
  last_ok TEXT, consecutive_failures INTEGER NOT NULL DEFAULT 0, etag TEXT,
  last_attempt TEXT, last_count INTEGER DEFAULT 0, error TEXT);
CREATE TABLE IF NOT EXISTS source_events(
  source_id TEXT NOT NULL, event_id TEXT NOT NULL, missing_since TEXT,
  PRIMARY KEY(source_id,event_id));
CREATE TABLE IF NOT EXISTS page_hashes(event_id TEXT PRIMARY KEY, digest TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS headlines(url TEXT PRIMARY KEY,published TEXT NOT NULL,payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS jobs(name TEXT PRIMARY KEY, last_success TEXT NOT NULL);
