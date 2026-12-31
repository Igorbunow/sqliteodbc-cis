{ Delphi with dbGo/ADO. Verification pending on Windows, including legacy versions. }
program ReadDelphi;
{$APPTYPE CONSOLE}
uses SysUtils, ActiveX, ADODB;

const
  ConnectionText = 'Provider=MSDASQL;DSN=CISDemo;';

procedure ReadLabel;
var
  Conn: TADOConnection;
  Query: TADOQuery;
begin
  Conn := TADOConnection.Create(nil);
  try
    Conn.LoginPrompt := False;
    Conn.ConnectionString := ConnectionText;
    Conn.Open;
    Query := TADOQuery.Create(Conn);
    Query.Connection := Conn;
    Query.SQL.Text := 'SELECT hex(label) AS Encoded FROM sample WHERE id = :id';
    Query.Parameters.ParamByName('id').Value := 1;
    Query.Open;
    if Query.Eof or (Query.Fields[0].AsString <> '436166C3A920E69DB1E4BAAC') then
      raise Exception.Create('Missing or unexpected label');
    Query.Next;
    if not Query.Eof then
      raise Exception.Create('Expected only one row');
    Query.Close;
    Conn.Close;
  finally
    Conn.Free;
  end;
end;

begin
  try
    if CoInitialize(nil) < 0 then
      raise Exception.Create('COM initialization failed');
    try
      ReadLabel;
      WriteLn('PASS UTF-8 bytes');
    finally
      CoUninitialize;
    end;
  except
    on E: Exception do
    begin
      WriteLn(E.Message);
      ExitCode := 1;
    end;
  end;
end.
