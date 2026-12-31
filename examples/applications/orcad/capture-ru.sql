-- Verification pending for the new generator on native Windows. Manual mapping tested.
-- UTF-8. Run once in a new capture-ru.db, with a local demo.txt you own.
-- Replace the example text file path before running the script if necessary.
BEGIN;
CREATE TABLE TMPPRTS (
    TMPPRTNO VARCHAR(64), RELPRTNO VARCHAR(64),
    USERNAME VARCHAR(64), CREATETIME VARCHAR(64)
);
CREATE TABLE Component (
    "Номер"       VARCHAR(64) NOT NULL PRIMARY KEY,
    "Тип"         VARCHAR(64),
    "Символ"      VARCHAR(64),
    "Корпус"      VARCHAR(64),
    "Номинал"     VARCHAR(64) NOT NULL,
    "Описание"    VARCHAR(64),
    "Примечание"  VARCHAR(64),
    "Модель"      VARCHAR(64),
    "Документ"    VARCHAR(64)
);
INSERT INTO Component VALUES
    ('R-010', 'Резистор', 'R', 'RES_0603', '10k', 'Точный 10к', 'Проверка ё', 'DEMO_R10K', 'C:\CISDemo\demo.txt'),
    ('R-047', 'Резистор', 'R', 'RES_0805', '47k', 'Обычный 47к', 'Проверка ё', 'DEMO_R47K', 'C:\CISDemo\demo.txt');
COMMIT;
SELECT "Номер", "Номинал", "Описание", "Примечание" FROM Component ORDER BY "Номер";
