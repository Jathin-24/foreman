from core.registry import Registry
from .planning import Planning, Reporter
from .specialists import BidLeveler, DelayRisk, SpecCompliance
from .store import ProjectStore
from .tools import Composer, Directory, DocSearch, POSystem, Schedule, SimMailbox, SubmittalLog, VendorDirectory


def build_registry(store: ProjectStore, mailbox: SimMailbox) -> Registry:
    """Add a capability = add its class here. The planner, MCP server and UI pick it up automatically."""
    reg = Registry()
    for provider in (mailbox, SubmittalLog(store), POSystem(store), Schedule(store), DocSearch(store), VendorDirectory(store), Directory(store), Composer(store),
                     DelayRisk(store), SpecCompliance(store), BidLeveler(store), Planning(store), Reporter(store)):
        for cap in provider.capabilities():
            reg.register(cap)
    return reg
