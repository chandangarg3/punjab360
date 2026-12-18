-- No copies of drafts, evidence, access tokens or unencrypted push endpoints.
CREATE TABLE signals (
  seq INTEGER PRIMARY KEY AUTOINCREMENT,
  dedup TEXT NOT NULL UNIQUE,
  at INTEGER NOT NULL,
  event TEXT NOT NULL,
  card TEXT NOT NULL,
  digest TEXT NOT NULL,
  note TEXT NOT NULL,
  message TEXT NOT NULL
);
CREATE INDEX signal_inbox ON signals(at DESC,seq DESC) WHERE message != '';
CREATE TRIGGER immutable_signals BEFORE UPDATE ON signals BEGIN
 SELECT RAISE(ABORT,'append only');
END;
CREATE TRIGGER keep_signals BEFORE DELETE ON signals BEGIN
 SELECT RAISE(ABORT,'append only');
END;
CREATE TRIGGER signal_entry AFTER INSERT ON signals BEGIN
 INSERT INTO timeline(at,event,note) VALUES(NEW.at,NEW.event,NEW.card);
END;
CREATE TABLE push_device (
  id INTEGER PRIMARY KEY CHECK(id=1),
  binding TEXT NOT NULL,
  sealed TEXT NOT NULL,
  since INTEGER NOT NULL
);
CREATE TABLE deliveries (
  signal INTEGER PRIMARY KEY,
  attempts INTEGER NOT NULL DEFAULT 0,
  lease INTEGER NOT NULL DEFAULT 0
);
CREATE TRIGGER pending_push AFTER INSERT ON signals WHEN NEW.message!='' BEGIN
 INSERT INTO deliveries(signal) SELECT NEW.seq FROM push_device WHERE NEW.at>=since;
END;
CREATE TRIGGER forget_push AFTER DELETE ON push_device BEGIN
 DELETE FROM deliveries;
END;
CREATE TRIGGER revoke_push AFTER UPDATE OF revoked,generation ON device BEGIN
 DELETE FROM push_device;
END;
CREATE TRIGGER drop_push AFTER DELETE ON device BEGIN
 DELETE FROM push_device;
END;
CREATE TABLE poll_status (
  id INTEGER PRIMARY KEY CHECK(id=1),
  at INTEGER NOT NULL,
  failed_since INTEGER NOT NULL
);
CREATE VIEW audit_entries AS
 SELECT 4*seq AS position, at, event, '' AS card, '' AS digest, note FROM activity
 UNION ALL SELECT 4*seq+1,at,event,CAST(issue AS TEXT),content_hash,'console' FROM review_log
 UNION ALL SELECT 4*seq+2,at,event,card,digest,note FROM signals
 UNION ALL SELECT 4*seq+3,at,'image',CAST(issue AS TEXT),digest,'console' FROM photo_log
 UNION ALL SELECT -rowid,at,'request',target,digest,action FROM desk_requests;
