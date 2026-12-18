-- Image SHA-256 and issue number identify an unpublished, private JPEG.
CREATE TABLE photos (
 issue INTEGER NOT NULL, src TEXT NOT NULL, data TEXT NOT NULL,
 width INTEGER NOT NULL, height INTEGER NOT NULL, expires INTEGER NOT NULL,
 PRIMARY KEY(issue,src)
);
CREATE INDEX photo_expiry ON photos(expires);
CREATE TABLE photo_log (
 seq INTEGER PRIMARY KEY AUTOINCREMENT, at INTEGER NOT NULL, issue INTEGER NOT NULL, digest TEXT NOT NULL
);
CREATE TRIGGER photo_entry AFTER INSERT ON photos BEGIN
 INSERT INTO photo_log(at,issue,digest) VALUES(unixepoch(),NEW.issue,substr(NEW.src,15,64));
 INSERT INTO timeline(at,event,note) VALUES(unixepoch(),'image',NEW.issue);
END;
CREATE TRIGGER immutable_photos BEFORE UPDATE ON photo_log BEGIN
 SELECT RAISE(ABORT,'append only');
END;
CREATE TRIGGER keep_photo_log BEFORE DELETE ON photo_log BEGIN
 SELECT RAISE(ABORT,'append only');
END;
CREATE TRIGGER revoke_photos AFTER UPDATE OF revoked,generation ON device BEGIN
 DELETE FROM photos;
END;
CREATE TRIGGER forget_photos AFTER DELETE ON device BEGIN
 DELETE FROM photos;
END;
