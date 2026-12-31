"""Read a simulated register bank. Native Windows and macOS verification pending."""
from datetime import datetime, timedelta, timezone
from struct import Struct

from pymodbus.client import AsyncModbusTcpClient
from pymodbus.server import ModbusTcpServer
from pymodbus.simulator import DataType, SimData, SimDevice

HOST = "127.0.0.1"
PORT = 15020
UNIT = 1
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
SAMPLE = Struct(">IqHHi")
WORDS = Struct(">10H")
STRIDE = WORDS.size // 2


def encode(row):
    """Pack one complete sample, most significant word first."""
    seq, stamp, channel, value, quality = row
    seconds = (datetime.fromisoformat(stamp) - EPOCH) // timedelta(seconds=1)
    data = SAMPLE.pack(seq, seconds, int(channel[2]), int(quality == "OK"),
                       0 if value is None else value)
    return WORDS.unpack(data)


def decode(registers):
    if len(registers) != STRIDE:
        raise ValueError("Incomplete Modbus sample")
    seq, seconds, channel, valid, value = SAMPLE.unpack(WORDS.pack(*registers))
    if channel not in (1, 2) or valid not in (0, 1):
        raise ValueError("Unexpected Modbus channel or quality")
    stamp = (EPOCH + timedelta(seconds=seconds)).replace(tzinfo=None).isoformat() + "Z"
    return seq, stamp, f"CH{channel}", value if valid else None, "OK" if valid else "MISSING"


def register_server(rows):
    """Build a read-only simulator for validated rows inside an asyncio loop."""
    words = [word for row in rows for word in encode(row)]
    data = SimData(0, values=words, datatype=DataType.REGISTERS, readonly=True)
    return ModbusTcpServer(SimDevice(UNIT, data), address=(HOST, PORT))


async def replay(rows):
    """Serve one immutable batch locally and read each row with function 04."""
    server = register_server(rows)
    client = AsyncModbusTcpClient(HOST, port=PORT, timeout=3, retries=0)
    received = []
    try:
        try:
            await server.serve_forever(background=True)
        except (OSError, RuntimeError) as exc:
            raise OSError(f"Cannot start the Modbus simulator on {HOST}:{PORT}") from exc
        if not await client.connect():
            raise ConnectionError("Cannot connect to the local Modbus simulator")
        for i in range(len(rows)):
            reply = await client.read_input_registers(i * STRIDE, count=STRIDE, device_id=UNIT)
            if reply.isError():
                raise ValueError(f"Modbus sample {i + 1} failed: {reply}")
            received.append(decode(reply.registers))
    finally:
        client.close()
        await server.shutdown()
    if received != rows:
        raise ValueError("Modbus readback differs from the batch")
    return received
