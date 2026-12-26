//
//  MergedFileRow.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

@View
struct MergedFileRow {
    let file: MergedFile

    var body: some View {
        VStack(alignment: .leading, spacing: 1) {
            Text(file.path)
                .font(Theme.mono)
                .lineLimit(1)
            Text(file.patches.joined(separator: " + "))
                .font(Theme.detail)
                .foregroundStyle(.secondary)
                .lineLimit(1)
        }
        .padding(.horizontal, 10)
        .padding(.vertical, 4)
    }
}
