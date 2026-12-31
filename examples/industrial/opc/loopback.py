"""Local OPC UA simulator and reader. Native Windows and macOS verification pending."""
from datetime import datetime, timezone

from asyncua import Client, Server, ua

URL = "opc.tcp://127.0.0.1:48490/cis-meter/"
NAMESPACE = "urn:cis:example:meter"


async def replay(rows):
    """Read each simulated update over UA while the publisher holds it stable."""
    server = Server()
    await server.init()
    server.set_endpoint(URL)
    server.set_security_policy([ua.SecurityPolicyType.NoSecurity])
    server.set_identity_tokens([ua.AnonymousIdentityToken])
    idx = await server.register_namespace(NAMESPACE)
    tags = {}
    for channel in ("CH1", "CH2"):
        tags[channel] = await server.nodes.objects.add_variable(
            idx, channel, 0, ua.VariantType.Int32)

    result = []
    async with server:
        client = Client(URL, timeout=5)
        client.session_timeout = 60000
        async with client:
            ns = await client.get_namespace_index(NAMESPACE)
            for seq, stamp, channel, value, quality in rows:
                when = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
                code = ua.StatusCodes.Good if quality == "OK" else ua.StatusCodes.BadNoData
                variant = ua.Variant(value, ua.VariantType.Int32) if value is not None else ua.Variant()
                await tags[channel].write_attribute(ua.AttributeIds.Value, ua.DataValue(
                    Value=variant, StatusCode=ua.StatusCode(code), SourceTimestamp=when))
                remote = client.get_node(ua.NodeId(tags[channel].nodeid.Identifier, ns))
                sample = await remote.read_data_value(raise_on_bad_status=False)
                if sample.SourceTimestamp is None or sample.SourceTimestamp.utcoffset() is None:
                    raise ValueError("Missing OPC UA source time")
                if sample.StatusCode.value == ua.StatusCodes.Good:
                    measured, label = sample.Value.Value, "OK"
                elif sample.StatusCode.value == ua.StatusCodes.BadNoData:
                    measured, label = None, "MISSING"
                else:
                    raise ValueError(f"Unexpected OPC UA status {sample.StatusCode}")
                source = sample.SourceTimestamp.astimezone(timezone.utc)
                if source != when:
                    raise ValueError("OPC UA source time changed")
                result.append((seq, source.strftime("%Y-%m-%dT%H:%M:%SZ"), channel, measured, label))
    if result != rows:
        raise ValueError("OPC UA values or quality changed in transit")
    return result
