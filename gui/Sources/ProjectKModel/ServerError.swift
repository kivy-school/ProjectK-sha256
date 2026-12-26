//
//  ServerError.swift
//  ProjectK
//

/// Why a call of the server came to nothing.
public enum ServerError: Error, Equatable, Sendable {
    /// No answer came: the `projectk` command was stopped.
    case unreachable(String)
    /// The server said no, in its own words.
    case refused(String)
    /// The answer was not what the route gives.
    case unreadable(String)
    /// The app runs where there is no server to call.
    case unsupported(String)

    /// What to show.
    public var message: String {
        switch self {
        case .unreachable(let detail):
            "The server does not answer. Is the projectk command still running? (\(detail))"
        case .refused(let message), .unsupported(let message):
            message
        case .unreadable(let detail):
            "The server's answer could not be read: \(detail)"
        }
    }
}
