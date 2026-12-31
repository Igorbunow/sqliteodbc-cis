# OpenSCADA DAQ.ModBus

[SCADA examples](../README.md) · [Attributes to paste](attributes-verification-pending.txt) · [Word map](../README.md#two-channel-register-map)

This example targets the OpenSCADA project with
[DAQ.ModBus](https://oscada.ru/svn/trunk/OpenSCADA/doc/en/Modules/ModBus.html)
and [Transport.Sockets](https://oscada.ru/svn/trunk/OpenSCADA/doc/en/Modules/Sockets.html).
Python opens the database read-only through ODBC. OpenSCADA reads the
result from local Modbus input registers. This route needs no database
backend module inside OpenSCADA.

**OpenSCADA runtime verification pending.** The software tests checked
all 20 offsets against an actual FC04 reply. The configuration editor,
module syntax in the installed edition and display require a native run.

## Map a read-only training parameter

1. On a private host [serve the eight-row archive](../README.md#serve-a-local-snapshot)
   in `modbus` mode. Open an isolated, empty OpenSCADA project without
   plant connections or automatic device discovery.
2. In the Sockets transport module create a new **output transport**
   called `DemoMeterTCP`. Its destination is `TCP:127.0.0.1:15020`.
   The transport opens the client connection. No public listening socket
   or remote endpoint is needed.
3. In the ModBus data acquisition module create a controller named
   `DemoMeter`. Select the new Sockets transport, TCP protocol and
   address 1. Use a one-second acquisition period. Leave writes
   disabled. Select the local training objects only.
4. Create a **Standard (Prm)** parameter. Paste all lines from
   [the attributes file](attributes-verification-pending.txt) into
   **Attributes list**. An entry such as `RI_u2:7:r:ch1Valid:CH1 Valid`
   reads one unsigned 16-bit input word at offset 7, read-only.
   No register pairs are automatically swapped or interpreted as floats.
5. Enable the test objects. Inspect parameter attributes and the module's
   communication status. Check the columns below before creating any
   display. If communication fails, show **unavailable** even if earlier
   attributes are cached.

| Check | CH1 prefix `ch1` | CH2 prefix `ch2` |
| --- | ---: | ---: |
| `SeqHi` / `SeqLo` | 0 / 6 | 0 / 8 |
| `Channel` | 1 | 2 |
| `Valid` | 1 | 0 |
| `ValueHi` / `ValueLo` | 0 / 0 | 0 / 0 |
| Expected text | 0.000000 V | No reading |

For a local display first check the expected channel, then `Valid`.
Only value 1 permits conversion. Value 0 means missing. Treat other
codes as invalid. In an integer type wide enough for intermediate
results, subtract 65536 from `ValueHi` if it is at least 32768.
Multiply this signed high word by 65536, add `ValueLo` and divide
the result by 1000000.0 to display volts.

Stop the snapshot server to exercise the communication error state.
Disable the sample controller and transport and close the scratch
project. Never point this configuration at a live device.
