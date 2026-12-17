-- Sessions and challenges are private. Story copy stays in the existing private desk.
CREATE TABLE device (
  id INTEGER PRIMARY KEY CHECK(id=1),
  generation TEXT UNIQUE NOT NULL,
  access_id TEXT NOT NULL,
  credential TEXT NOT NULL,
  public_key TEXT NOT NULL,
  counter INTEGER NOT NULL,
  installation TEXT NOT NULL,
  enrolled INTEGER NOT NULL,
  revoked INTEGER,
  session_hash TEXT UNIQUE,
  opened INTEGER,
  last_seen INTEGER
);
CREATE TABLE challenges (
  nonce TEXT PRIMARY KEY,
  principal TEXT NOT NULL,
  purpose TEXT NOT NULL,
  binding TEXT NOT NULL,
  expires INTEGER NOT NULL
);
CREATE INDEX challenge_expiry ON challenges(expires);
CREATE TABLE rate (
  bucket TEXT PRIMARY KEY, hits INTEGER NOT NULL, until_time INTEGER NOT NULL
);
CREATE TABLE activity (
  seq INTEGER PRIMARY KEY AUTOINCREMENT,
  at INTEGER NOT NULL,
  event TEXT NOT NULL CHECK(event IN ('enrolled','login','logout','denied','revoked','expired','scan_unavailable')),
  card_id TEXT, content_hash TEXT,
  note TEXT NOT NULL CHECK(note IN ('device','access','session','verification','limit','origin','unavailable','manual','expired'))
);
CREATE TRIGGER immutable_activity BEFORE UPDATE ON activity BEGIN
 SELECT RAISE(ABORT,'append only');
END;
CREATE TRIGGER keep_activity BEFORE DELETE ON activity BEGIN
 SELECT RAISE(ABORT,'append only');
END;
CREATE TRIGGER enrolled AFTER INSERT ON device BEGIN
 INSERT INTO activity(at,event,note) VALUES(NEW.enrolled,'enrolled','device');
END;
CREATE TRIGGER session_start AFTER UPDATE OF opened ON device WHEN NEW.opened IS NOT NULL BEGIN
 INSERT INTO activity(at,event,note) VALUES(NEW.opened,'login','device');
END;
CREATE TRIGGER device_revoked AFTER UPDATE OF revoked ON device WHEN NEW.revoked IS NOT NULL BEGIN
 INSERT INTO activity(at,event,note) VALUES(NEW.revoked,'revoked','manual');
END;
