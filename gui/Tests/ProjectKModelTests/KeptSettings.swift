import ProjectKModel

/// `/api/settings` as the server reads what it is asked to keep.
struct KeptSettings: Decodable, Equatable {
    let values: [String: String]
    let variables: [EnvironmentVariable]
}
