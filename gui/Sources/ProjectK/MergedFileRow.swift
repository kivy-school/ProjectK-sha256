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
        HStack(spacing: Theme.gap) {
            Text(file.path)
                .font(Theme.mono)
                .lineLimit(1)
            Spacer()
            Text(file.patches.joined(separator: " + "))
                .font(Theme.detail)
                .foregroundStyle(.secondary)
                .lineLimit(1)
        }
        .padding(.horizontal, Theme.rowPad)
        .padding(.vertical, 5)
    }
}
