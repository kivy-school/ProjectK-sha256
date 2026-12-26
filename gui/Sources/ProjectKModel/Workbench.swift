//
//  Workbench.swift
//  ProjectK
//
//  What the app works on: the Kivy to build and the patches enabled for it,
//  the platforms to build for, and the build the server runs with them.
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
    /// The releases of Kivy this works with, the newest first.
    public private(set) var versions: [String] = []
    /// The oldest Kivy it takes.
    public private(set) var oldest = ""
    /// The repository a branch or a commit is taken from.
    public private(set) var repository = ""
    /// The tree of patches: its top folders.
    public private(set) var tree: [PatchNode] = []
    public private(set) var platforms: [PlatformInfo] = []
    public private(set) var pythons: [String] = []
    /// The wheels in the wheelhouse.
    public private(set) var wheels: [String] = []
    public private(set) var isLoaded = false

    // MARK: What is picked

    /// What the Kivy to build is named by: a version, a branch or a commit.
    public private(set) var sourceKind = SourceKind.version
    /// What is typed for each kind. Each keeps its own while another is
    /// looked at.
    private var sourceTexts: [SourceKind: String] = [.branch: "master"]
    /// The enabled patches, by name. Groups are not in it: a group is
    /// enabled as far as the patches under it are.
    public private(set) var enabledPatches: Set<String> = []
    public private(set) var chosenPlatforms: Set<String> = []
    public private(set) var chosenPythons: Set<String> = []

    // MARK: What is set for every build

    /// The page beside the side bar. The bar of tabs writes it, and so
    /// does what sends there, like a platform that needs a setting.
    public var page = Page.patches
    /// Whether what the enabled patches come to is shown beside them.
    public var showsSummary = false
    /// What can be set, with what the server has kept and found for each.
    public private(set) var options: [SettingOption] = []
    /// What is typed for each option, by the variable it sets.
    private var optionTexts: [String: String] = [:]
    /// The other variables of the environment, as they are typed.
    public private(set) var variables: [VariableRow] = []
    /// Why what is typed was not kept, to show beside it.
    public private(set) var settingsProblem: String?

    // MARK: What comes of it

    /// The version of Kivy the source is, once the server has said it: a
    /// branch and a commit have one too, and the patches go by it.
    public private(set) var kivyVersion: String?
    /// The patches that are for that Kivy, by name.
    public private(set) var offeredPatches: Set<String> = []
    /// Why what is typed is no Kivy that can be built.
    public private(set) var sourceProblem: String?
    /// Whether the server is being asked what the source is.
    public private(set) var isResolving = false
    /// The enabled patches as the one patch they are merged into.
    public private(set) var mergedFiles: [MergedFile] = []
    /// What the enabled patches add to how Kivy is built.
    public private(set) var mergedSettings: [BuildSetting] = []
    public private(set) var build: BuildRun?
    /// What went wrong last, to show until it is dismissed.
    public private(set) var problem: String?

    @ObservationIgnored private let server: Server
    @ObservationIgnored private let pollInterval: Duration
    @ObservationIgnored private let typingPause: Duration
    @ObservationIgnored private var previewTask: Task<Void, Never>?
    @ObservationIgnored private var followTask: Task<Void, Never>?
    @ObservationIgnored private var settingsTask: Task<Void, Never>?
    /// The id of the next row of `variables`.
    @ObservationIgnored private var nextVariable = 0

    /// - Parameter typingPause: How long nothing has to be typed before the
    ///   server is asked what the typed source is.
    public init(
        server: Server = .page, pollInterval: Duration = .milliseconds(400),
        typingPause: Duration = .milliseconds(350)
    ) {
        self.server = server
        self.pollInterval = pollInterval
        self.typingPause = typingPause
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
            oldest = state.oldest
            repository = state.repository
            tree = state.tree
            platforms = state.platforms
            pythons = state.pythons
            wheels = state.wheels
            options = state.settings.options
            if !isLoaded {
                // From then on they are what is typed here.
                optionTexts = Dictionary(
                    state.settings.options.map { ($0.name, $0.value) }, uniquingKeysWith: { first, _ in first })
                variables = state.settings.variables.map { newVariable(name: $0.name, value: $0.value) }
                sourceTexts[.version] = state.versions.first ?? ""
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

    // MARK: - The Kivy to build

    /// What is typed for the picked kind.
    public var sourceText: String {
        sourceTexts[sourceKind] ?? ""
    }

    /// The Kivy to build, as it is picked and typed.
    public var source: KivySource {
        KivySource(kind: sourceKind, value: sourceText.trimmingCharacters(in: .whitespaces))
    }

    /// The Kivy to build in a line, with the version a branch or a commit
    /// turned out to be: `Kivy 2.3.2`, `Kivy master (3.0.0.dev0)`.
    public var kivyTitle: String {
        guard let kivyVersion, sourceKind != .version else { return source.label }
        return "\(source.label) (\(kivyVersion))"
    }

    public func pick(kind: SourceKind) {
        guard kind != sourceKind else { return }
        sourceKind = kind
        schedulePreview()
    }

    /// Takes what is typed into the field of the picked kind. The server is
    /// asked what it is once the typing pauses.
    public func type(_ text: String) {
        guard text != sourceText else { return }
        sourceTexts[sourceKind] = text
        schedulePreview(typed: true)
    }

    // MARK: - Picking patches

    /// Every patch of the tree, in the order they are merged in.
    public var patches: [PatchNode] {
        tree.flatMap(\.patches)
    }

    /// The enabled patches, in the order they are merged in: the tree's.
    public var orderedPatches: [String] {
        patches.map(\.name).filter(enabledPatches.contains)
    }

    /// Whether a patch is for the Kivy that is picked, or a group has a
    /// patch under it that is.
    public func isOffered(_ node: PatchNode) -> Bool {
        node.patches.contains { offeredPatches.contains($0.name) }
    }

    /// How many of the patches under a node are for the Kivy that is picked.
    public func offeredCount(in node: PatchNode) -> Int {
        node.patches.count { offeredPatches.contains($0.name) }
    }

    /// How many of the patches under a node are enabled.
    public func enabledCount(in node: PatchNode) -> Int {
        node.patches.count { enabledPatches.contains($0.name) }
    }

    /// Whether every patch under a node that is for the picked Kivy is
    /// enabled: what a group's checkbox says.
    public func isEnabled(_ node: PatchNode) -> Bool {
        let offered = offeredCount(in: node)
        return offered > 0 && enabledCount(in: node) == offered
    }

    /// Enables or disables a patch, or with the name of a group every patch
    /// under it that is for the picked Kivy.
    public func setPatches(_ name: String, enabled: Bool) {
        guard let node = node(named: name, in: tree) else { return }
        for patch in node.patches {
            if !enabled {
                enabledPatches.remove(patch.name)
            } else if offeredPatches.contains(patch.name) {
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

    // MARK: - Picking what to build for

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
        guard !source.value.isEmpty else { return "Type the \(sourceKind.rawValue) of Kivy to build." }
        if let sourceProblem {
            return sourceProblem
        }
        guard kivyVersion != nil, !isResolving else { return "Looking up \(source.label)…" }
        let chosen = platforms.filter { chosenPlatforms.contains($0.name) }
        guard !chosen.isEmpty else { return "Choose a platform to build for." }
        guard !chosenPythons.isEmpty else { return "Choose a Python to build for." }
        if let without = chosen.first(where: { chosenPythons.isDisjoint(with: $0.pythons) }) {
            return "None of the chosen Pythons has \(without.title) wheels."
        }
        if let settingsProblem {
            return "A setting was not kept: \(settingsProblem)"
        }
        // What a chosen platform still needs set, in the server's words.
        if let stopped = chosen.first(where: { !$0.problem.isEmpty }) {
            return stopped.problem
        }
        return nil
    }

    // MARK: - Settings

    /// What is typed for an option.
    public func optionText(_ name: String) -> String {
        optionTexts[name] ?? ""
    }

    /// Takes what is typed for an option. The server keeps it once the
    /// typing pauses.
    public func setOption(_ name: String, to text: String) {
        guard options.contains(where: { $0.name == name }), text != optionText(name) else { return }
        optionTexts[name] = text
        scheduleSettings(typed: true)
    }

    /// Adds a row for another variable of the environment. It is kept once
    /// it has a name.
    public func addVariable() {
        variables.append(newVariable())
    }

    /// The row of `variables` with an id, as it is now.
    public func variable(_ id: Int) -> VariableRow? {
        variables.first { $0.id == id }
    }

    public func removeVariable(_ id: Int) {
        guard let index = variables.firstIndex(where: { $0.id == id }) else { return }
        let removed = variables.remove(at: index)
        if !removed.name.trimmingCharacters(in: .whitespaces).isEmpty {
            scheduleSettings()
        }
    }

    public func setVariable(_ id: Int, name: String) {
        guard let index = variables.firstIndex(where: { $0.id == id }), variables[index].name != name else { return }
        variables[index].name = name
        scheduleSettings(typed: true)
    }

    public func setVariable(_ id: Int, value: String) {
        guard let index = variables.firstIndex(where: { $0.id == id }), variables[index].value != value else { return }
        variables[index].value = value
        scheduleSettings(typed: true)
    }

    private func newVariable(name: String = "", value: String = "") -> VariableRow {
        nextVariable += 1
        return VariableRow(id: nextVariable, name: name, value: value)
    }

    /// What is typed, as the server is to keep it: an option with nothing
    /// typed is not set, and a row without a name is no variable yet.
    private var settingsOrder: SettingsOrder {
        SettingsOrder(
            values: optionTexts
                .mapValues { $0.trimmingCharacters(in: .whitespaces) }
                .filter { !$0.value.isEmpty },
            variables: variables
                .map { EnvironmentVariable(name: $0.name.trimmingCharacters(in: .whitespaces), value: $0.value) }
                .filter { !$0.name.isEmpty }
        )
    }

    private func scheduleSettings(typed: Bool = false) {
        settingsTask?.cancel()
        let pause = typed ? typingPause : .zero
        settingsTask = Task {
            if pause > .zero {
                try? await Task.sleep(for: pause)
            }
            if !Task.isCancelled {
                await keepSettings()
            }
        }
    }

    /// Has the server keep what is typed. It answers with what that comes
    /// to: what each option is found to be, and what the platforms need.
    private func keepSettings() async {
        let order = settingsOrder
        do {
            let state: ServerState = try await server.post("/api/settings", order)
            // What was typed meanwhile is kept by a call of its own.
            guard order == settingsOrder else { return }
            options = state.settings.options
            platforms = state.platforms
            settingsProblem = nil
        } catch {
            guard order == settingsOrder else { return }
            if case .refused(let why)? = error as? ServerError {
                // What is typed is no setting: said beside it.
                settingsProblem = why
            } else {
                show(error)
            }
        }
    }

    // MARK: - What the picks come to

    /// Has the server asked what the source is and what the enabled patches
    /// come to for it: at once after a pick, after a pause in typing.
    private func schedulePreview(typed: Bool = false) {
        previewTask?.cancel()
        isResolving = !source.value.isEmpty
        let pause = typed ? typingPause : .zero
        previewTask = Task {
            if pause > .zero {
                try? await Task.sleep(for: pause)
            }
            if !Task.isCancelled {
                await refreshPreview()
            }
        }
    }

    private func refreshPreview() async {
        let order = PatchOrder(source: source, patches: orderedPatches)
        guard !order.source.value.isEmpty else {
            forget()
            sourceProblem = nil
            return
        }
        do {
            let preview: PatchPreview = try await server.post("/api/preview", order)
            // What was picked meanwhile has an answer of its own coming.
            guard order == PatchOrder(source: source, patches: orderedPatches) else { return }
            kivyVersion = preview.version
            offeredPatches = Set(preview.offered)
            // A patch that is not for this Kivy cannot stay enabled.
            enabledPatches.formIntersection(offeredPatches)
            mergedFiles = preview.files
            mergedSettings = preview.settings
            sourceProblem = nil
            isResolving = false
        } catch {
            guard order == PatchOrder(source: source, patches: orderedPatches) else { return }
            forget()
            if case .refused(let why)? = error as? ServerError {
                // What is typed is no Kivy: said beside the field.
                sourceProblem = why
            } else {
                sourceProblem = "The server could not be asked."
                show(error)
            }
        }
    }

    /// Nothing is known of the source any more.
    private func forget() {
        kivyVersion = nil
        offeredPatches = []
        mergedFiles = []
        mergedSettings = []
        isResolving = false
    }

    // MARK: - Building

    public var isBuilding: Bool {
        build?.isRunning ?? false
    }

    public var canBuild: Bool {
        blocker == nil && !isBuilding
    }

    /// Has the server patch the picked Kivy with the enabled patches and
    /// build its wheels, and follows what it prints. Whether the build was
    /// started.
    @discardableResult
    public func startBuild() async -> Bool {
        // What was typed in the settings a moment ago is part of it.
        await settingsTask?.value
        guard canBuild else { return false }
        let order = BuildOrder(
            source: source,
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

    /// Waits for what is under way: the source and the merged patch being
    /// asked for, and a build being followed to its end.
    public func settle() async {
        await previewTask?.value
        await settingsTask?.value
        await followTask?.value
    }
}
