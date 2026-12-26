//
//  BuildHeader.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// A build at a glance: its status and the step it is at, what it was asked
/// to build, and while it runs the button that cancels it.
@View
struct BuildHeader {
    let build: BuildRun
    let wheelhouse: String
    let cancel: () -> Void

    var body: some View {
        HStack(spacing: Theme.pad) {
            VStack(alignment: .leading, spacing: 6) {
                BuildStatusLine(build: build)
                Text(order)
                    .font(Theme.detail)
                    .foregroundStyle(.secondary)
                    .lineLimit(2)
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            if build.isRunning {
                ActionButton(title: "Cancel build", color: Theme.bad, action: cancel)
            }
        }
        .padding(.horizontal, Theme.rowPad)
        .padding(.vertical, 12)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Theme.card)
        .cornerRadius(Theme.corner)
    }

    /// What it was asked to build.
    private var order: String {
        guard let order = build.order else { return "Build \(build.number)" }
        let patches = order.patches.isEmpty ? "as released" : "with \(order.patches.joined(separator: ", "))"
        let target = "\(order.platforms.joined(separator: ", ")) · \(order.pythons.joined(separator: ", "))"
        return "Build \(build.number): Kivy \(order.kivy) \(patches) · \(target) · into \(wheelhouse)"
    }
}
