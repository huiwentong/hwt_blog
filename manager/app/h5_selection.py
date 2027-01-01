"""Select a publishable subset of a scanned site, without reading or uploading files."""
from collections import defaultdict, deque
from copy import copy

from app.h5_bundle import H5Bundle


class H5Selection:
    def __init__(self, bundle: H5Bundle):
        self.bundle = bundle
        self.pages = set(bundle.pages)
        self.children = {
            path: sorted({ref.target for ref in source.refs if ref.target is not None},
                         key=lambda item: (item not in self.pages, str(item).casefold()))
            for path, source in bundle.sources.items()
        }
        self.children.update(bundle.directories)
        self.owners = defaultdict(set)
        for source, children in self.children.items():
            for child in children:
                self.owners[child].add(source)
        self.excluded = set()
        # A stable shortest path for the tree, even when pages link back to one another.
        self.parents = self._reachable()
        self.select_all()

    def _reachable(self):
        parents = {self.bundle.entry: None}
        pending = deque(parents)
        while pending:
            source = pending.popleft()
            for child in self.children.get(source, ()):
                if child not in parents and child not in self.excluded:
                    parents[child] = source
                    pending.append(child)
        return parents

    def select_all(self):
        self.excluded.clear()
        self.active = set(self.parents)
        self.selected = self.bundle

    def entry_only(self):
        self.excluded = self.pages - {self.bundle.entry}
        self._update()

    def check(self, node, checked):
        if node == self.bundle.entry:
            return
        if checked:
            if node in self.bundle.directories:
                self.excluded.difference_update(self.bundle.directories[node])
            # Selecting a nested item also restores the path needed to access it.
            while node is not None and node not in self.active:
                self.excluded.discard(node)
                if self.owners[node] & self.active:
                    break
                node = self.parents[node]
        else:
            self.excluded.add(node)
        self._update()

    def _update(self):
        # Recompute from the entry, not from the displayed parent. Shared dependencies
        # survive if any selected source still needs them, disconnected cycles do not.
        active = set(self._reachable())
        original = self.bundle
        selected = copy(original)
        selected.pages = [p for p in original.pages if p in active]
        selected.assets = [p for p in original.assets if p in active]
        selected.inline = {k: v for k, v in original.inline.items() if k in active}
        selected.sources = {k: v for k, v in original.sources.items() if k in active}
        selected.directories = {}
        for folder, files in original.directories.items():
            kept = [p for p in files if p in active]
            if folder in active and kept:
                selected.directories[folder] = kept
            else:
                active.discard(folder)
        self.active = active
        self.selected = selected
