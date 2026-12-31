// JNI. Native verification pending on Windows and macOS.
public final class ReadDemo {
    private static native String readLabel();

    public static void main(String[] args) {
        System.loadLibrary("cisread");
        if (!"Caf\u00e9 \u6771\u4eac".equals(readLabel())) {
            throw new IllegalStateException("Unexpected Unicode label");
        }
        System.out.println("PASS Unicode label");
    }
}
