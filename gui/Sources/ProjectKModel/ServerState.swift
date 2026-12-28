//
//  ServerState.swift
//  ProjectK
//

/// What there is to pick from, and where the wheels go: `/api/state`.
public struct ServerState: Decodable, Equatable, Sendable {
    /// The folder the `projectk` command was started in.
    public let project: String
    public let wheelhouse: String
    /// The folder of the project an export of the patches goes to.
    public let exportFolder: String
    /// Why the releases could not be listed, or nothing.
    public let error: String
    /// The releases of Kivy this works with, the newest first.
    public let versions: [String]
    /// The oldest Kivy it takes.
    public let oldest: String
    /// The repository a branch or a commit is taken from, like `kivy/kivy`.
    public let repository: String
    /// The tree of patches: its top folders.
    public let tree: [PatchNode]
    public let platforms: [PlatformInfo]
    /// The Pythons a wheel can be built for, like `cp313`.
    public let pythons: [String]
    public let hostPlatform: String
    public let hostPython: String
    /// The wheels in the wheelhouse.
    public let wheels: [String]
    /// The number of the last build of this run of the server, if any.
    public let build: Int?
    /// What is set for every build.
    public let settings: SettingsState

    public init(
        project: String, wheelhouse: String, exportFolder: String = "", error: String = "", versions: [String],
        oldest: String = "",
        repository: String = "", tree: [PatchNode],
        platforms: [PlatformInfo], pythons: [String], hostPlatform: String, hostPython: String,
        wheels: [String] = [], build: Int? = nil, settings: SettingsState = SettingsState()
    ) {
        self.project = project
        self.wheelhouse = wheelhouse
        self.exportFolder = exportFolder
        self.error = error
        self.versions = versions
        self.oldest = oldest
        self.repository = repository
        self.tree = tree
        self.platforms = platforms
        self.pythons = pythons
        self.hostPlatform = hostPlatform
        self.hostPython = hostPython
        self.wheels = wheels
        self.build = build
        self.settings = settings
    }
}
