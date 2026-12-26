//
//  BuildLog.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// What a build printed, the newest line in view.
@View
struct BuildLog {
    let lines: [LogLine]

    var body: some View {
        ScrollView {
            LazyVStack(alignment: .leading, spacing: 1) {
                ForEach(lines) { line in
                    LogRow(line: line)
                }
            }
            .padding(10)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
        .defaultScrollAnchor(.bottom)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(Theme.log)
        .cornerRadius(Theme.corner)
    }
}
