-- UTF-8. Native verification pending on Windows (including legacy) and macOS.
CREATE TABLE sample(id INTEGER PRIMARY KEY, label VARCHAR(64));
INSERT INTO sample VALUES (1, 'Café 東京');
SELECT id, label, hex(label) FROM sample;
