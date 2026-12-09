"""AppContext: machine sessions and telemetry."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.gui


def test_telemetry_from_a_stopped_monitor_is_dropped(themed, qtbot, monkeypatch) -> None:
    """Monitors stop on a background thread: a last reading may arrive after unwatch or
    shutdown (when the context can already be deleted) and must be ignored."""
    from torchcor_studio.core import gpu
    from torchcor_studio.core.settings import LOCAL_MACHINE_ID, Store
    from torchcor_studio.ui.context import AppContext

    callbacks = []

    class FakeMonitor:
        def __init__(self, machine, interval, callback) -> None:  # noqa: ANN001
            callbacks.append(callback)

        def start(self) -> None: ...

        def stop(self) -> None: ...

    monkeypatch.setattr(gpu, "GpuMonitor", FakeMonitor)
    ctx = AppContext(Store())
    sess = ctx.session(LOCAL_MACHINE_ID)
    received = []
    ctx.telemetry.connect(lambda mid, samples: received.append(samples))

    ctx._start_monitor(sess)
    first = callbacks[-1]
    first(["reading 1"])
    assert received == [["reading 1"]] and sess.samples == ["reading 1"]

    ctx._stop_monitor(sess)
    first(["late reading"])  # after unwatch: dropped
    ctx._start_monitor(sess)  # a new monitor replaces it
    first(["stale reading"])  # the old monitor's callback is ignored
    callbacks[-1](["reading 2"])
    assert received == [["reading 1"], ["reading 2"]]
    ctx.shutdown()


def test_the_keeper_reconnects_dropped_machines_but_not_refused_logins(themed, qtbot) -> None:
    """A connected remote machine is checked every minute: one out of reach is tried again
    until it answers; one that refuses the login is left alone (no account lockouts)."""
    from torchcor_studio.core.machines import MachineError, MachineUnreachable
    from torchcor_studio.core.models import MachineKind, MachineProfile
    from torchcor_studio.core.settings import LOCAL_MACHINE_ID, Store
    from torchcor_studio.ui.context import AppContext, MachineState

    outcomes: list = [MachineUnreachable("no network"), True, MachineError("Authentication failed")]
    calls: list[str] = []

    class Box:
        def __init__(self, name: str) -> None:
            self.name = name

        def keep_alive(self) -> bool:
            calls.append(self.name)
            outcome = outcomes.pop(0)
            if isinstance(outcome, Exception):
                raise outcome
            return outcome

        def close(self) -> None: ...

    store = Store()
    profile = MachineProfile(name="gpu box", kind=MachineKind.SSH, host="gpu.example.org", username="me")
    store.upsert_machine(profile)
    ctx = AppContext(store)
    sess = ctx.session(profile.id)
    sess.machine, sess.state = Box("remote"), MachineState.CONNECTED
    local = ctx.session(LOCAL_MACHINE_ID)
    local.machine, local.state = Box("local"), MachineState.CONNECTED  # nothing to keep locally

    ctx._keep_alive()
    qtbot.waitUntil(lambda: sess.state == MachineState.ERROR)
    assert sess.error == "no network"
    ctx._keep_alive()  # out of reach: tried again, and back
    qtbot.waitUntil(lambda: sess.state == MachineState.CONNECTED)
    assert sess.error == ""
    ctx._keep_alive()
    qtbot.waitUntil(lambda: sess.state == MachineState.ERROR)
    ctx._keep_alive()  # a refused login is not tried again
    qtbot.wait(50)
    assert calls == ["remote"] * 3
    ctx.shutdown()


def test_every_machine_is_connected_as_the_app_opens_a_few_at_a_time(themed, monkeypatch) -> None:
    """Choosing a machine later finds it connected: all of them are connected at start, this
    computer and the last one used first, three at a time so the worker threads stay free."""
    from torchcor_studio.core.models import MachineKind, MachineProfile
    from torchcor_studio.core.settings import LOCAL_MACHINE_ID, Store
    from torchcor_studio.ui.context import AppContext

    store = Store()
    boxes = [MachineProfile(name=f"box {i}", kind=MachineKind.SSH, host=f"box{i}.example.org", username="me")
             for i in range(4)]
    for profile in boxes:
        store.upsert_machine(profile)
    store.settings.last_machine_id = boxes[2].id
    ctx = AppContext(store)
    started: list[tuple[str, object]] = []
    monkeypatch.setattr(ctx, "connect_machine", lambda machine_id, on_ready=None, **k: started.append((machine_id, on_ready)))
    ctx.reattach()
    assert [mid for mid, _ in started] == [LOCAL_MACHINE_ID, boxes[2].id, boxes[0].id]  # three at once
    started[0][1](None)  # one is ready: the next one starts
    assert [mid for mid, _ in started][3:] == [boxes[1].id]
    store.remove_machine(boxes[3].id)  # removed while waiting its turn: skipped
    started[1][1](None)
    started[2][1](None)
    assert len(started) == 4
    ctx.shutdown()


def test_devices_are_still_read_a_while_after_their_page_moves_on(themed, qtbot, monkeypatch) -> None:
    """Switching to another machine and back finds the first one live, with its recent
    readings (the charts): its monitor carries on for a while before it stops."""
    from torchcor_studio.core import gpu
    from torchcor_studio.core.settings import LOCAL_MACHINE_ID, Store
    from torchcor_studio.ui.context import AppContext, MachineState

    monitors = []

    class FakeMonitor:
        def __init__(self, machine, interval, callback) -> None:  # noqa: ANN001
            self.callback, self.stopped = callback, False
            monitors.append(self)

        def start(self) -> None: ...

        def stop(self) -> None:
            self.stopped = True

    monkeypatch.setattr(gpu, "GpuMonitor", FakeMonitor)
    monkeypatch.setattr(AppContext, "TELEMETRY_LINGER_MS", 80)
    ctx = AppContext(Store())
    sess = ctx.session(LOCAL_MACHINE_ID)
    sess.machine, sess.state = object(), MachineState.CONNECTED
    assert ctx.readings(LOCAL_MACHINE_ID) == []

    ctx.watch_telemetry(LOCAL_MACHINE_ID)
    for i in range(3):
        monitors[0].callback([f"reading {i}"])
    ctx.unwatch_telemetry(LOCAL_MACHINE_ID)  # another machine is shown
    ctx.watch_telemetry(LOCAL_MACHINE_ID)  # and this one again, soon after
    assert len(monitors) == 1 and sess.monitor is monitors[0]
    assert ctx.readings(LOCAL_MACHINE_ID) == [["reading 0"], ["reading 1"], ["reading 2"]]
    qtbot.wait(150)
    assert sess.monitor is monitors[0]  # still watched: never stopped

    ctx.unwatch_telemetry(LOCAL_MACHINE_ID)
    qtbot.waitUntil(lambda: sess.monitor is None)  # nobody came back: it stops
    assert ctx.readings(LOCAL_MACHINE_ID) == [["reading 2"]]  # just the latest one
    ctx.shutdown()


def test_connecting_takes_a_first_device_reading(themed, qtbot, monkeypatch) -> None:
    """The first page to show a machine has its device cards at once: a reading is taken
    while connecting, though no monitor runs until a page shows the machine."""
    from torchcor_studio.core import gpu
    from torchcor_studio.core.models import (
        EnvironmentReport,
        GPUSample,
        MachineKind,
        MachineProfile,
    )
    from torchcor_studio.core.settings import Store
    from torchcor_studio.ui import context
    from torchcor_studio.ui.context import AppContext, MachineState

    reading = [GPUSample(index=0, name="RTX 4090", utilization=12.0)]

    class Box:
        python = ""

        def __init__(self, profile: MachineProfile) -> None:
            self.profile, self.name = profile, profile.name

        def connect(self) -> None: ...

        def probe_environment(self, python: str | None = None) -> EnvironmentReport:
            return EnvironmentReport(python="/usr/bin/python3")

        def close(self) -> None: ...

    monkeypatch.setattr(context, "create_machine", Box)
    monkeypatch.setattr(context, "find_data_folders", lambda machine: None)
    monkeypatch.setattr(gpu, "sample_once", lambda machine: reading)
    store = Store()
    profile = MachineProfile(name="gpu box", kind=MachineKind.SSH, host="gpu.example.org", username="me")
    store.upsert_machine(profile)
    ctx = AppContext(store)
    monkeypatch.setattr(ctx, "refresh_runs", lambda *a, **k: None)
    seen: list = []
    ctx.telemetry.connect(lambda machine_id, samples: seen.append((machine_id, samples)))
    ctx.connect_machine(profile.id)
    qtbot.waitUntil(lambda: ctx.session(profile.id).state == MachineState.CONNECTED)
    assert ctx.readings(profile.id) == [reading] and seen == [(profile.id, reading)]
    assert ctx.session(profile.id).monitor is None
    ctx.shutdown()
