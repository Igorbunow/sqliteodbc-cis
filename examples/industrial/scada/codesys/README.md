# CODESYS Structured Text and a simulated register bank

[SCADA examples](../README.md) · [Function block](FB_DemoMeter.st) · [Word map](../README.md#two-channel-register-map)

**CODESYS verification pending.** The block was compiled to C by
[matiec](https://github.com/beremiz/matiec) and exercised with
[host vectors](../../../../cis-fork/tests/check_meter_st.c).
The CODESYS editor, Modbus package, runtime and mapping still need
verification. This is a display decoder for local synthetic data.
No device download, real PLC, write request or output mapping is needed.

## Check the decoder in simulation

1. Create a blank offline training project with Structured Text.
   Add a function block named `FB_DemoMeter`. Copy the declarations and
   implementation from [FB_DemoMeter.st](FB_DemoMeter.st) into their
   corresponding panes. Omit the outer lines already supplied by the
   editor, including `END_FUNCTION_BLOCK` in a split editor.
2. Declare two instances in a test program and supply constant inputs.
   Keep the program in software simulation. The following numbers
   reproduce the two latest records of the standard batch.

~~~iecst
PROGRAM PLC_PRG
VAR
    first : FB_DemoMeter;
    second : FB_DemoMeter;
END_VAR

first(xReadOK := TRUE, wExpectedChannel := 1, wChannel := 1,
      wQuality := 1, wHigh := 0, wLow := 0);
second(xReadOK := TRUE, wExpectedChannel := 2, wChannel := 2,
       wQuality := 0, wHigh := 0, wLow := 0);
END_PROGRAM
~~~

3. Watch the two instances. Expect `first.xValid` with `lrVolts = 0`
   and `second.xMissing`. Display `lrVolts` **only when xValid is true**.
   Missing and error cases clear the numeric output.
4. Change the first pair to `WORD#16#FFFF` and `WORD#16#FFFF`.
   Expect −1 microvolt. Set `xReadOK` false to represent a failed
   refresh. Expect `xError`, with both `xValid` and `xMissing` false.

## Optional local runtime route

Use a software runtime that supports the required Modbus TCP client
and local loopback. Some simulation modes do not perform I/O. Stay
with the constant test if the software runtime lacks this support.

1. Start the [ODBC register snapshot](../README.md#serve-a-local-snapshot)
   on the runtime host. Use a private local runtime only.
2. Configure one Modbus TCP server entry under the client. Set
   `127.0.0.1`, port `15020`, unit `1`. In the
   [channel editor](https://content.helpme-codesys.com/en/CODESYS%20Modbus/_mod_edt_slave_com_channel.html)
   select **Read Input Registers (04)**, offset **0**, length **20**.
   Use a slow local read, for example once per second. No writes.
3. Map the returned words in order. For the first instance use offsets
   6, 7, 8, 9 for channel, quality, high word and low word. For the
   second use 16, 17, 18, 19. Leave the expected channel constants in
   place. Drive `xReadOK` from the current successful transaction and
   the runtime's communication status. Clear it on error or timeout.
   Keeping it permanently true is suitable only for constant inputs.
4. Compare both results with the constant test. Stop the snapshot server
   and ensure old register values no longer appear valid. Stop simulation
   and discard only the training project.

The high word is sign-extended before combining the pair in a DINT.
A 32-bit signed integer preserves the full microvolt range. The conversion
to LREAL is for display only.
