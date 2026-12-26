//
//  BuildRun.swift
//  ProjectK
//

/// A build the server runs or has run, as far as the app has followed it.
public struct BuildRun: Equatable, Sendable {
    public let number: Int
    /// What it was asked to build, once the server has said it.
    public internal(set) var order: BuildOrder?
    public internal(set) var status: BuildStatus = .running
    /// Why it failed, or nothing.
    public internal(set) var error = ""
    /// The wheels it made.
    public internal(set) var wheels: [String] = []
    /// The last lines it printed, `Workbench.logLimit` at most.
    public internal(set) var lines: [LogLine] = []
    /// How many lines it has printed in all.
    public internal(set) var lineCount = 0
    /// The step it is at: its last `== ` line.
    public internal(set) var step = ""

    public var isRunning: Bool { status == .running }

    /// Takes in what the build printed since it was last asked, keeping the
    /// last `limit` lines.
    mutating func take(_ progress: BuildProgress, limit: Int) {
        for text in progress.lines {
            lines.append(LogLine(id: lineCount, text: text))
            lineCount += 1
            if text.hasPrefix("== ") {
                step = String(text.dropFirst(3))
            }
        }
        if lines.count > limit {
            lines.removeFirst(lines.count - limit)
        }
        status = progress.status
        error = progress.error
        order = progress.order ?? order
        wheels = progress.wheels
    }
}
