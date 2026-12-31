{ InTouch SQL Access QuickScript. Vendor runtime verification pending. }
{ One button action. DemoSecond selects missing CH2 instead of the valid CH1 zero. }
DemoState = "ERROR";
DemoVolts = 0;
DemoCleanup = 0;
DemoRows = 0;
DemoWanted = 6;
DemoWhere = "Seq = 6";
IF DemoSecond THEN
    DemoWanted = 8;
    DemoWhere = "Seq = 8";
ENDIF;
DemoRC = SQLConnect(DemoConn, "DSN=DemoMeter;");
IF DemoRC == 0 THEN
    DemoRC = SQLSelect(DemoConn, "Reading", "MeterDemo", DemoWhere, "Seq");
    IF DemoRC == 0 THEN
        DemoRows = SQLNumRows(DemoConn);
        IF DemoRows == 1 THEN
            DemoSeq = 0;
            DemoQuality = "";
            DemoChannel = "";
            DemoStamp = "";
            DemoRC = SQLFirst(DemoConn);
            IF DemoRC == 0 AND DemoSeq == DemoWanted AND DemoStamp <> "" THEN
                IF DemoSeq == 6 AND DemoChannel == "CH1" AND DemoQuality == "OK" THEN
                    DemoVolts = DemoUV / 1000000.0;
                    DemoState = "OK";
                ENDIF;
                IF DemoSeq == 8 AND DemoChannel == "CH2" AND DemoQuality == "MISSING" THEN
                    DemoState = "MISSING";
                ENDIF;
            ENDIF;
        ENDIF;
        DemoCleanup = SQLEnd(DemoConn);
    ENDIF;
    DemoClose = SQLDisconnect(DemoConn);
    IF DemoCleanup <> 0 OR DemoClose <> 0 THEN
        DemoState = "ERROR";
    ENDIF;
ENDIF;
