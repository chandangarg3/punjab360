-- Only operation identities, never unpublished copy.
CREATE TABLE desk_requests (
 operation TEXT PRIMARY KEY, at INTEGER NOT NULL, action TEXT NOT NULL,
 target TEXT NOT NULL, digest TEXT NOT NULL
);
CREATE TRIGGER immutable_requests BEFORE UPDATE ON desk_requests BEGIN
 SELECT RAISE(ABORT,'append only');
END;
CREATE TRIGGER keep_requests BEFORE DELETE ON desk_requests BEGIN
 SELECT RAISE(ABORT,'append only');
END;
CREATE TRIGGER request_entry AFTER INSERT ON desk_requests BEGIN
 INSERT INTO timeline(at,event,note) VALUES(NEW.at,'request',NEW.action);
END;
