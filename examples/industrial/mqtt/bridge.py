"""Synthetic local MQTT exchange. Native Windows and macOS verification pending."""
from contextlib import contextmanager
import json
from queue import Empty, Queue
from threading import Event
from uuid import uuid4

import paho.mqtt.client as mqtt

HOST = "127.0.0.1"
PORT = 18884
HISTORY = "cis/demo/history"
TIMEOUT = 5
FIELDS = ("Seq", "RecordedUTC", "Channel", "Microvolts", "Quality")


@contextmanager
def session(topic=None):
    """A clean client, optionally subscribed before any publishing starts."""
    ready = Event()
    messages = Queue(maxsize=256)

    def connected(client, userdata, flags, reason, props):
        if reason.is_failure:
            return
        if topic is None:
            ready.set()
        else:
            client.subscribe(topic, qos=1)

    def subscribed(client, userdata, mid, codes, props):
        if len(codes) == 1 and codes[0].value == 1:
            ready.set()

    def delivered(client, userdata, message):
        if not message.retain and message.topic == topic and not messages.full():
            messages.put_nowait(message.payload)

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, reconnect_on_failure=False)
    client.on_connect = connected
    client.on_subscribe = subscribed
    client.on_message = delivered
    client.connect(HOST, PORT, keepalive=30)
    client.loop_start()
    try:
        if not ready.wait(TIMEOUT):
            raise TimeoutError("Check the local MQTT broker and QoS 1 subscription")
        yield client, messages
    finally:
        client.disconnect()
        client.loop_stop()


def send(client, topic, data):
    receipt = client.publish(topic, json.dumps(data, separators=(",", ":")), qos=1, retain=False)
    if receipt.rc != mqtt.MQTT_ERR_SUCCESS:
        raise ConnectionError(f"MQTT publish failed with code {receipt.rc}")
    receipt.wait_for_publish(timeout=TIMEOUT)
    if not receipt.is_published():
        raise TimeoutError("MQTT publish was not acknowledged")


def replay(rows):
    """Exchange a batch on a private topic and suppress identical QoS 1 repeats."""
    topic = "cis/demo/samples/" + uuid4().hex
    received = {}
    with session(topic) as (_, inbox), session() as (publisher, _):
        for expected in rows:
            send(publisher, topic, dict(zip(FIELDS, expected)))
            for _attempt in range(16):
                try:
                    sample = json.loads(inbox.get(timeout=TIMEOUT))
                except Empty as exc:
                    raise TimeoutError("MQTT sample did not arrive") from exc
                if not isinstance(sample, dict) or set(sample) != set(FIELDS):
                    raise ValueError("Unexpected MQTT fields")
                row = tuple(sample[key] for key in FIELDS)
                if type(row[0]) is not int or (row[3] is not None and type(row[3]) is not int):
                    raise ValueError("Invalid MQTT sequence or measurement")
                if row[0] in received:
                    if received[row[0]] != row:
                        raise ValueError("Conflicting MQTT repeat")
                    continue
                if row != expected:
                    raise ValueError("Unexpected MQTT order or content")
                received[row[0]] = row
                break
            else:
                raise ValueError("Too many repeated MQTT messages")
    return list(received.values())


def publish_history(rows):
    """Send one complete ODBC result to the local Node-RED flow."""
    with session() as (publisher, _):
        send(publisher, HISTORY, [dict(zip(FIELDS, row)) for row in rows])
