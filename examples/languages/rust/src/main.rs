// Native verification pending on Windows and macOS.
use odbc_api::{ConnectionOptions, Cursor, Environment};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let env = Environment::new()?;
    let db = env.connect_with_connection_string("DSN=CISDemo;", ConnectionOptions::default())?;
    let mut result = db
        .execute("SELECT label FROM sample WHERE id = ?", &1_i32, None)?
        .ok_or("expected a result set")?;
    let mut label = Vec::new();
    let mut row = result.next_row()?.ok_or("missing id 1")?;
    if !row.get_wide_text(1, &mut label)? || String::from_utf16(&label)? != "Café 東京" {
        return Err("missing or unexpected label".into());
    }
    println!("PASS {}", String::from_utf16(&label)?);
    Ok(())
}
