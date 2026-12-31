// Verification pending. Only for an isolated JDK 7 image that already has the bridge.
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

public final class LegacyBridge {
    public static void main(String[] args) throws Exception {
        Class.forName("sun.jdbc.odbc.JdbcOdbcDriver");
        try (Connection db = DriverManager.getConnection("jdbc:odbc:CISDemo");
             PreparedStatement query = db.prepareStatement(
                 "SELECT hex(label) FROM sample WHERE id = ?")) {
            query.setInt(1, 1);
            try (ResultSet rows = query.executeQuery()) {
                if (!rows.next() || !"436166C3A920E69DB1E4BAAC".equals(rows.getString(1))) {
                    throw new IllegalStateException("Missing or unexpected demo label");
                }
                System.out.println("PASS UTF-8 bytes");
            }
        }
    }
}
