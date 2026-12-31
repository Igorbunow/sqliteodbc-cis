# Siemens WinCC Runtime Professional

[SCADA examples](../README.md) · [ADO reader](../ReadMeter.vbs) · [Fixture check](CheckMeter.vbs)

**Runtime verification pending.** This example is for PC Runtime
Professional with VBScript and ADO. It uses no PLC, I/O tags, changes
to a real project or cyclic scripts. Other WinCC editions, including
Unified, need separate verification.

## Prepare and read

1. On a disposable Windows PC follow the [shared setup](../README.md#start-with-the-reference-display).
   Use the eight-row database and a read-only `DemoMeter` DSN visible to
   the runtime account. Match the bitness of the runtime, MSDASQL and
   the ODBC driver. Close the database editor before the test.
2. Run the [Windows Script Host check](../README.md#windows-script-host-and-wincc)
   first, using the host with that same bitness. The expected result has
   two rows. The script uses `ADODB.Connection` through MSDASQL and the
   Windows ODBC manager. The [SQL equivalent](../latest.sql) is useful
   for comparing the result in a separate query tool.
3. In a new training project create two VBS functions without parameters.
   Copy `Function ReadMeter()` through its `End Function` from
   [ReadMeter.vbs](../ReadMeter.vbs). Exclude the WScript lines.
   Then add [CheckMeter.vbs](CheckMeter.vbs) as `CheckMeter`. If the
   editor generates function headers and footers, paste the bodies only.
4. Add a button named **Read sample** to a blank screen. Put this line
   in its VBS click action. Follow the
   [Siemens Trace reference](https://docs.tia.siemens.cloud/r/en-us/v21/vbs-object-model-panels-comfort-panels-rt-advanced-rt-professional/methods-panels-comfort-panels-rt-advanced-rt-professional/methods-s-z-panels-comfort-panels-rt-advanced-rt-professional/trace-panels-comfort-panels-rt-advanced-rt-professional)
   to view the script diagnostics.

~~~vb
HMIRuntime.Trace CheckMeter() & vbCrLf
~~~

5. Start only the simulated local project. Press once. Require all three lines.

~~~text
PASS DemoMeter
CH1 #6 2025-01-01T00:00:05Z 0 uV OK
CH2 #8 2025-01-01T00:00:07Z No reading MISSING
~~~

The checker matches this exact fixture, including UTC, units, quality,
channel order and line endings. For another batch trace `ReadMeter()`
directly. A nonempty result alone cannot prove correctness.

**Troubleshooting.** An open error calls for checking DSN visibility,
architecture and the provider. A fetch error after a successful open
needs comparison with the [C89 reader](../../legacy/README.md). Wine
11 reproduced an ADO fetch failure. The standalone checker passed with
synthetic strings under both Wine script hosts. That check does not
exercise a WinCC project or fix Wine ADO. Close the training runtime
and remove only the scratch project and its dedicated DSN after use.
