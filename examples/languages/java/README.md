# Java with ODBC

[Catalog](../../README.md) · [Prepare CISDemo](../../SETUP.md) · [C++ prerequisites](../cpp/README.md)

**Verification pending** on Windows, macOS and the old JDBC bridge.
The default route uses [ReadDemo.java](ReadDemo.java) and a small
[JNI library](bridge.cpp) calling the same [C++ code](../cpp/reader.hpp)
as the native example. No external JDBC service or direct SQLite JAR is used.

## Modern JDK

Use a full JDK with headers, for example OpenJDK 17 or 21. Set `JAVA_HOME`
to that JDK and put its bin directory on PATH. Java, your C++ compiler,
ODBC manager and driver must have matching CPU types. From a **fresh**
`examples/languages/java` directory run `javac -h . ReadDemo.java`.
This generates the class and the C header. Build the library **once**.

**Linux** with `g++` and unixODBC development headers

~~~sh
g++ -std=c++98 -shared -fPIC -I"$JAVA_HOME/include" -I"$JAVA_HOME/include/linux" bridge.cpp -lodbc -o libcisread.so
~~~

**macOS** with Command Line Tools, the selected JDK and Homebrew unixODBC

~~~sh
odbc=$(brew --prefix unixodbc)
clang++ -dynamiclib -I"$JAVA_HOME/include" -I"$JAVA_HOME/include/darwin" -I"$odbc/include" bridge.cpp -L"$odbc/lib" -lodbc -o libcisread.dylib
~~~

**Windows** in a matching Visual Studio Developer Command Prompt

~~~bat
cl /nologo /LD /EHsc /I"%JAVA_HOME%\include" /I"%JAVA_HOME%\include\win32" bridge.cpp odbc32.lib /Fecisread.dll
~~~

Run `java -Xcheck:jni -Djava.library.path=. ReadDemo` from that trusted
folder. Expect `PASS Unicode label`. For newer JDKs that require
[explicit native access](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html),
use `java --enable-native-access=ALL-UNNAMED -Djava.library.path=. ReadDemo`
with just the trusted example on the classpath. `UnsatisfiedLinkError`
points to the JNI library, its dependencies or architecture. Verify the
[C++ reader](../cpp/README.md) separately.

## Existing JDK 7 bridge

[LegacyBridge.java](LegacyBridge.java) is for an offline installation
that **already includes** the [JDBC–ODBC bridge](https://docs.oracle.com/javase/7/docs/technotes/guides/jdbc/bridge.html).
It was removed from JDK 8. On the old installation run
`javac LegacyBridge.java` and `java LegacyBridge` in this directory.
The URL is `jdbc:odbc:CISDemo`. Expect `PASS UTF-8 bytes`.
A compiler targeting Java 7 can check the source but cannot supply the bridge.
Do not transplant old runtime classes into a new JVM.
