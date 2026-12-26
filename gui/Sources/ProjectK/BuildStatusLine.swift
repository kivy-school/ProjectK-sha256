//
//  BuildStatusLine.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

@View
struct BuildStatusLine {
    let build: BuildRun

    var body: some View {
        HStack(spacing: 8) {
            Circle()
                .fill(Theme.color(of: build.status))
                .frame(width: 9, height: 9)
            Text(Theme.word(for: build.status))
                .bold()
                // The longest of the words, so the step beside it stays put.
                .frame(width: 76, alignment: .leading)
            Text(build.error.isEmpty ? build.step : build.error)
                .foregroundStyle(.secondary)
                .lineLimit(1)
                .frame(maxWidth: .infinity, alignment: .leading)
        }
    }
}
