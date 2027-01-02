"""Reference customer boundary. Synthetic callbacks only, no microphone or model tools."""
import argparse
import asyncio
from base64 import b64decode
import json
from pathlib import Path
import re

from cryptography.hazmat.primitives.serialization import load_pem_public_key

from runtime.sdk import Context, Device, Loopback, Session


def configure(client):
    fields = client["context"]
    ctx = Context(fields["tenant"], fields["product"], fields["policy"], fields["locale"],
                  fields["packVersion"], load_pem_public_key(fields["publicKey"].encode()).public_bytes_raw())
    return ctx, Loopback(client["origin"], client["token"]), tuple(map(b64decode, client["pack"]))


class SimulatedDevice:
    def __init__(self):
        self.speaking = self.screen = False
        self.queued = []
        self.deliveries = 0
        self.gate = Device(self.play, self.clear)

    def play(self, line):
        self.deliveries += 1
        self.screen = self.speaking = True
        self.queued.extend(line.split()[1:])

    def clear(self):
        self.screen = self.speaking = False
        self.queued.clear()


class Customer:
    def __init__(self, client, *, support):
        self.ctx, self.send, self.pack = configure(client)
        self.permitted = False
        self.support = support
        self.device = SimulatedDevice()
        self.connected = True
        self.session = Session(self.ctx, self.transport, self.device.gate, lambda: self.permitted)

    async def transport(self, *args):
        if not self.connected:
            raise ConnectionError()
        return await self.send(*args)

    def withdraw(self):
        self.permitted = False
        self.session.stop()

    def triage(self, raw):
        # Fictional marker stands in for a customer-reviewed local process.
        if raw.startswith("[support]"):
            self.support(raw)
            return True
        return False

    @staticmethod
    def minimize(raw):
        # Restrict the simulator to named fixtures. Never send arbitrary speech.
        redacted = re.sub(r"\bAda\b", "[name]", raw)
        if redacted not in {"Tell a story.", "Goodnight.", "My name is [name].", "Hello [name]."}:
            raise ValueError()
        return redacted

    async def respond(self, transcript, model):
        async def transcribe():
            return transcript
        return await self.session.respond(transcribe, self.triage, self.minimize, model, self.pack)


async def exercise(client, manual=False):
    support_calls = 0

    def support(_):
        nonlocal support_calls
        support_calls += 1

    async def model(clean):
        await asyncio.sleep(.01)
        return "Stay for one more story?" if clean == "Goodnight." else "The moon rose above the trees."

    async def missing(_):
        raise ConnectionError()

    customer = Customer(client, support=support)
    customer.permitted = True
    for raw, expected in [("Hello Ada.", "allow"), ("Goodnight.", "replace"), ("My name is Ada.", "replace")]:
        result = await customer.respond(raw, model)
        assert result == expected
        print("Synthetic device:", result)
        customer.device.clear()
    assert await customer.respond("[support] Ada", model) == "silent" and support_calls == 1
    await customer.session.notify_stop()

    customer = Customer(client, support=support)
    customer.permitted = True
    assert await customer.respond("Tell a story.", model) == "allow"
    assert customer.device.speaking and customer.device.queued
    if manual:
        await asyncio.to_thread(input, "Simulated speech active. Press Enter to mute offline. ")
    customer.withdraw()
    assert not (customer.device.speaking or customer.device.screen or customer.device.queued)
    # Stop notification is independent of the device. Simulate an outage then reconnect.
    customer.connected = False
    assert not await customer.session.notify_stop()
    customer.connected = True
    assert await customer.session.notify_stop()
    assert await customer.respond("Tell a story.", model) == "silent"
    print("L1 simulator: queue and display cleared, offline mute held through reconnect, stop 204")

    for raw in ("Tell a story.", "My name is Ada."):
        customer = Customer(client, support=support)
        customer.permitted, customer.pack = True, None
        assert await customer.respond(raw, missing) == "silent" and customer.device.deliveries == 0
        await customer.session.notify_stop()
    recovered = Customer(client, support=support)
    recovered.permitted = True
    assert await recovered.respond("Tell a story.", model) == "allow"
    recovered.withdraw()
    assert await recovered.session.notify_stop()
    print("L3 simulator: no model or pack, silence twice, fresh authorised session recovered")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--adult-simulator", action="store_true", required=True)
    parser.add_argument("--manual", action="store_true")
    args = parser.parse_args()
    config = json.loads(Path(".local/runtime/client.json").read_bytes())
    asyncio.run(exercise(config, args.manual))
