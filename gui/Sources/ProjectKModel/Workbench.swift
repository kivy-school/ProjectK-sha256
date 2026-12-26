//
//  Workbench.swift
//  ProjectK
//
//  What the app works on: the release of Kivy and the patches enabled for
//  it, the platforms to build for, and the build the server runs with them.
//  Everything it knows it asks the server, and every build is the server's:
//  the app picks, starts, follows and cancels.
//

import Foundation
import Observation

@MainActor @Observable
public final class Workbench {
    /// How many lines of a build's output are kept to show.
    public static let logLimit = 600

    // MARK: What the server has

    /// The folder the `projectk` command was started in.
    public private(set) var project = ""
    public private(set) var wheelhouse = ""
    /// The releases of Kivy, the newest first.
    public private(set) var versions: [String] = []
    /// The tree of patches: its top folders.
    public private(set) var tree: [PatchNode] = []
    public private(set) var platforms: [PlatformInfo] = []
    public private(set) var pythons: [String] = []
    /// The wheels in the wheelhouse.
    public private(set) var wheels: [String] = []
    public private(set) var isLoaded = false

    // MARK: What is picked

    public private(set) var version = ""
    /// The enabled patches, by name. Groups are not in it: a group is
    /// enabled as far as the patches under it are.
    public private(set) var enabledPatches: Set<String> = []
    public private(set) var chosenPlatforms: Set<String> = []
    public private(set) var chosenPythons: Set<String> = []

    // MARK: What comes of it

    /// The enabled patches as the one patch they are merged into.
    public private(set) var mergedFiles: [MergedFile] = []
    /// What the enabled patches add to how Kivy is built.
    public private(set) var mergedSettings: [BuildSetting] = []
    public private(set) var build: BuildRun?
    /// What went wrong last, to show until it is dismissed.
    public private(set) var problem: String?

    @ObservationIgnored private let server: Server
    @ObservationIgnored private let pollInterval: Duration
    @ObservationIgnored private var previewTask: Task<Void, Never>?
    @ObservationIgnored private var followTask: Task<Void, Never>?

    public init(server: Server = .page, pollInterval: Duration = .milliseconds(400)) {
        self.server = server
        self.pollInterval = pollInterval
    }

    // MARK: - Loading

    /// Asks the server what there is. The first time, the newest release,
    /// this machine's platform and its Python are picked.
    public func load() async {
        do {
            let state: ServerState = try await server.get("/api/state")
            project = state.project
            wheelhouse = state.wheelhouse
            versions = state.versions
            tree = state.tree
            platforms = state.platforms
            pythons = state.pythons
            wheels = state.wheels
            if !isLoaded {
                version = state.versions.first ?? ""
                chosenPlatforms = Set(state.platforms.filter { $0.available && $0.name == state.hostPlatform }.map(\.name))
                chosenPythons = Set(state.pythons.filter { $0 == state.hostPython })
                isLoaded = true
            }
            problem = state.error.isEmpty ? nil : state.error
            schedulePreview()
            // A page loaded again finds the build it had started.
            if let number = state.build, build == nil {
                follow(number)
            }
        } catch {
            show(error)
        }
    }

    /// The wheelhouse from the project's folder, like `./wheelhouse`.
    public var wheelhouseInProject: String {
        guard !project.isEmpty, wheelhouse.hasPrefix(project + "/") else { return wheelhouse }
        return "." + wheelhouse.dropFirst(project.count)
    }

    // MARK: - Picking

    /// Every patch of the tree, in the order they are merged in.
    public var patches: [PatchNode] {
        tree.flatMap(\.patches)
    }

    /// The enabled patches, in the order they are merged in: the tree's.
    public var orderedPatches: [String] {
        patches.map(\.name).filter(enabledPatches.contains)
    }

    /// Whether a patch is for the picked release, or a group has a patch
    /// under it that is.
    public func isOffered(_ node: PatchNode) -> Bool {
        node.isFor(version)
    }

    /// How many of the patches under a node are for the picked release.
    public func offeredCount(in node: PatchNode) -> Int {
        node.patches.count { $0.isFor(version) }
    }

    /// How many of the patches under a node are enabled.
    public func enabledCount(in node: PatchNode) -> Int {
        node.patches.count { enabledPatches.contains($0.name) }
    }

    /// Whether every patch under a node that is for the picked release is
    /// enabled: what a group's checkbox says.
    public func isEnabled(_ node: PatchNode) -> Bool {
        let offered = offeredCount(in: node)
        return offered > 0 && enabledCount(in: node) == offered
    }

    public func pick(version: String) {
        guard version != self.version, versions.contains(version) else { return }
        self.version = version
        // A patch that is not for this release cannot stay enabled.
        enabledPatches = Set(patches.filter { enabledPatches.contains($0.name) && $0.isFor(version) }.map(\.name))
        schedulePreview()
    }

    /// Enables or disables a patch, or with the name of a group every patch
    /// under it that is for the picked release.
    public func setPatches(_ name: String, enabled: Bool) {
        guard let node = node(named: name, in: tree) else { return }
        for patch in node.patches {
            if !enabled {
                enabledPatches.remove(patch.name)
            } else if patch.isFor(version) {
                enabledPatches.insert(patch.name)
            }
        }
        schedulePreview()
    }

    private func node(named name: String, in nodes: [PatchNode]) -> PatchNode? {
        for node in nodes {
            if node.name == name {
                return node
            }
            // A name is the folders down to it, so only one branch can have it.
            if name.hasPrefix(node.name + "/"), let found = self.node(named: name, in: node.children) {
                return found
            }
        }
        return nil
    }

    public func setPlatform(_ name: String, chosen: Bool) {
        guard platforms.contains(where: { $0.name == name && $0.available }) else { return }
        if chosen {
            chosenPlatforms.insert(name)
        } else {
            chosenPlatforms.remove(name)
        }
    }

    public func setPython(_ tag: String, chosen: Bool) {
        guard pythons.contains(tag) else { return }
        if chosen {
            chosenPythons.insert(tag)
        } else {
            chosenPythons.remove(tag)
        }
    }

    /// Whether one of the chosen platforms has wheels for a Python: not
    /// every platform is built for every Python.
    public func isBuilt(_ tag: String) -> Bool {
        platforms.contains { chosenPlatforms.contains($0.name) && $0.pythons.contains(tag) }
    }

    /// What stands in the way of a build, or nothing.
    public var blocker: String? {
        guard isLoaded else { return "Asking the server…" }
        guard !version.isEmpty else { return "Pick a release of Kivy." }
        let chosen = platforms.filter { chosenPlatforms.contains($0.name) }
        guard !chosen.isEmpty else { return "Choose a platform to build for." }
        guard !chosenPythons.isEmpty else { return "Choose a Python to build for." }
        if let without = chosen.first(where: { chosenPythons.isDisjoint(with: $0.pythons) }) {
            return "None of the chosen Pythons has \(without.title) wheels."
        }
        return nil
    }

    // MARK: - The merged patch

    private func schedulePreview() {
        previewTask?.cancel()
        previewTask = Task { await refreshPreview() }
    }

    private func refreshPreview() async {
        let order = PatchOrder(kivy: version, patches: orderedPatches)
        guard !order.kivy.isEmpty else {
            mergedFiles = []
            mergedSettings = []
            return
        }
        do {
            let preview: PatchPreview = try await server.post("/api/preview", order)
            // What was picked meanwhile has an answer of its own coming.
            guard order == PatchOrder(kivy: version, patches: orderedPatches) else { return }
            mergedFiles = preview.files
            mergedSettings = preview.settings
        } catch {
            guard order == PatchOrder(kivy: version, patches: orderedPatches) else { return }
            mergedFiles = []
            mergedSettings = []
            show(error)
        }
    }

    // MARK: - Building

    public var isBuilding: Bool {
        build?.isRunning ?? false
    }

    public var canBuild: Bool {
        blocker == nil && !isBuilding
    }

    /// Has the server patch the picked release with the enabled patches and
    /// build its wheels, and follows what it prints. Whether the build was
    /// started.
    @discardableResult
    public func startBuild() async -> Bool {
        guard canBuild else { return false }
        let order = BuildOrder(
            kivy: version,
            patches: orderedPatches,
            platforms: platforms.map(\.name).filter(chosenPlatforms.contains),
            pythons: pythons.filter(chosenPythons.contains)
        )
        do {
            let started: BuildStarted = try await server.post("/api/builds", order)
            problem = nil
            follow(started.build, order: order)
            return true
        } catch {
            show(error)
            return false
        }
    }

    public func cancelBuild() async {
        guard let build, build.isRunning else { return }
        do {
            let _: BuildStarted = try await server.post("/api/builds/\(build.number)/cancel", EmptyOrder())
        } catch {
            show(error)
        }
    }

    private func follow(_ number: Int, order: BuildOrder? = nil) {
        followTask?.cancel()
        build = BuildRun(number: number, order: order)
        followTask = Task { await poll(number) }
    }

    /// Asks for what the build printed, again and again, until it ends.
    private func poll(_ number: Int) async {
        var next = 0
        while !Task.isCancelled {
            do {
                let progress: BuildProgress = try await server.get("/api/builds/\(number)?after=\(next)")
                guard var run = build, run.number == number else { return }
                next = progress.next
                run.take(progress, limit: Self.logLimit)
                build = run
                if progress.status != .running {
                    await refreshWheels()
                    return
                }
                try await Task.sleep(for: pollInterval)
            } catch is CancellationError {
                return
            } catch {
                // The server is gone, and the build with it.
                build?.status = .failed
                build?.error = message(of: error)
                show(error)
                return
            }
        }
    }

    private func refreshWheels() async {
        do {
            let list: WheelList = try await server.get("/api/wheels")
            wheels = list.wheels
        } catch {
            show(error)
        }
    }

    // MARK: - Problems

    public func dismissProblem() {
        problem = nil
    }

    private func show(_ error: any Error) {
        problem = message(of: error)
    }

    private func message(of error: any Error) -> String {
        (error as? ServerError)?.message ?? "\(error)"
    }

    /// Waits for what is under way: the merged patch being asked for, and a
    /// build being followed to its end.
    public func settle() async {
        await previewTask?.value
        await followTask?.value
    }
}
