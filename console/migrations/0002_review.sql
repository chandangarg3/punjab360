-- Draft text stays on the private card. Notes and hold reasons never leave the console.
CREATE TABLE review_notes (
  issue INTEGER PRIMARY KEY, note TEXT NOT NULL, reason TEXT NOT NULL
);
CREATE TABLE review_writes (
  issue INTEGER PRIMARY KEY, operation TEXT NOT NULL, until_time INTEGER NOT NULL
);
CREATE TABLE review_log (
  seq INTEGER PRIMARY KEY AUTOINCREMENT, operation TEXT NOT NULL UNIQUE,
  at INTEGER NOT NULL, issue INTEGER NOT NULL, content_hash TEXT NOT NULL,
  event TEXT NOT NULL CHECK(event IN ('saved','held','rejected','queued'))
);
CREATE TRIGGER immutable_review BEFORE UPDATE ON review_log BEGIN
 SELECT RAISE(ABORT,'append only');
END;
CREATE TRIGGER keep_review BEFORE DELETE ON review_log BEGIN
 SELECT RAISE(ABORT,'append only');
END;
CREATE TABLE timeline (
  seq INTEGER PRIMARY KEY AUTOINCREMENT, at INTEGER NOT NULL, event TEXT NOT NULL, note TEXT NOT NULL
);
INSERT INTO timeline(at,event,note) SELECT at,event,note FROM activity ORDER BY seq;
CREATE TRIGGER access_entry AFTER INSERT ON activity BEGIN
 INSERT INTO timeline(at,event,note) VALUES(NEW.at,NEW.event,NEW.note);
END;
CREATE TRIGGER review_entry AFTER INSERT ON review_log BEGIN
 INSERT INTO timeline(at,event,note) VALUES(NEW.at,NEW.event,NEW.issue);
END;
CREATE TRIGGER immutable_timeline BEFORE UPDATE ON timeline BEGIN
 SELECT RAISE(ABORT,'append only');
END;
CREATE TRIGGER keep_timeline BEFORE DELETE ON timeline BEGIN
 SELECT RAISE(ABORT,'append only');
END;
