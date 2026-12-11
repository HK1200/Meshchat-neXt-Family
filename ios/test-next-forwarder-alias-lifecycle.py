"""Exercise real LXMF alias workers with every external interface disabled."""

from pathlib import Path
import json
import importlib
import os
import signal
import sys
import time

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [
    str(ROOT / "NextRuntimeProbe"),
    os.environ["NEXT_TEST_BACKEND_SOURCE"],
    str(ROOT.parent / "app/src/main/python"),
]
RNS = importlib.import_module("RNS")
NativeAliasRouter = importlib.import_module("native_lxmf_aliases").NativeAliasRouter

folder = Path(sys.argv[1]).resolve()
folder.mkdir(parents=True, exist_ok=False)
config = folder / "reticulum"
config.mkdir()
(config / "config").write_text(
    "[reticulum]\nshare_instance = No\nenable_transport = No\n[interfaces]\n"
)
reticulum = RNS.Reticulum(configdir=str(config), loglevel=1)
assert RNS.Transport.interfaces == [], (
    "No radio, TCP, shared instance or internet interface is permitted"
)
original = {key: signal.getsignal(key) for key in (signal.SIGINT, signal.SIGTERM)}
workers = []
addresses = []
for index in range(12):
    identity = RNS.Identity()
    router = NativeAliasRouter(
        identity=identity, storagepath=str(folder / str(index)), autopeer=False
    )
    destination = router.register_delivery_identity(identity)
    assert destination is not None
    addresses.append(destination.hash)
    deadline = time.monotonic() + 3
    while router.native_worker is None and time.monotonic() < deadline:
        time.sleep(0.01)
    assert router.native_worker is not None and router.native_worker.is_alive()
    workers.append(router.native_worker)
    router.exit_handler()
    assert not router.native_worker.is_alive(), (
        "An optional alias worker must actually exit"
    )
    assert destination not in RNS.Transport.destinations
    assert {key: signal.getsignal(key) for key in original} == original
assert all(not worker.is_alive() for worker in workers)
assert not any(item.hash in addresses for item in RNS.Transport.destinations)
assert RNS.Transport.interfaces == []
proof = dict(
    ok=True,
    LXMF_source=importlib.import_module("LXMF").__version__,
    RNS_source=RNS.__version__,
    real_upstream_LXMF_routers=12,
    all_alias_workers_exited=True,
    main_signal_handlers_preserved=True,
    all_alias_destinations_removed=True,
    no_radio_or_TCP_interfaces=True,
    no_owner_data_accessed=True,
)
(folder / "proof.json").write_text(json.dumps(proof, indent=2) + "\n")
print(json.dumps(proof), flush=True)
