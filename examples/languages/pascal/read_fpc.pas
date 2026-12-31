{ Free Pascal SQLDB. Native verification pending on Windows and macOS. }
program ReadFPC;
{$mode objfpc}{$H+}
uses SysUtils, DB, SQLDB, ODBCConn;

var
  Conn: TODBCConnection;
  Tx: TSQLTransaction;
  Query: TSQLQuery;
begin
  Conn := TODBCConnection.Create(nil);
  try
    Tx := TSQLTransaction.Create(Conn);
    Query := TSQLQuery.Create(Conn);
    Conn.DatabaseName := 'CISDemo';
    Tx.Database := Conn;
    Conn.Transaction := Tx;
    Query.Database := Conn;
    Query.Transaction := Tx;
    Conn.Open;
    Tx.StartTransaction;
    try
      Query.SQL.Text := 'SELECT hex(label) AS Encoded FROM sample WHERE id = :id';
      Query.Params.ParamByName('id').AsInteger := 1;
      Query.Open;
      if Query.EOF or (Query.Fields[0].AsString <> '436166C3A920E69DB1E4BAAC') then
        raise Exception.Create('Missing or unexpected label');
      Query.Next;
      if not Query.EOF then
        raise Exception.Create('Expected only one row');
      Query.Close;
    finally
      Tx.Rollback;
    end;
  finally
    Conn.Free;
  end;
  WriteLn('PASS UTF-8 bytes');
end.
