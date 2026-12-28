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
        HStack(alignment: .top, spacing: 8) {
            VStack(alignment: .leading, spacing: 1) {
                Text(file.path)
                    .font(Theme.mono)
                    .lineLimit(1)
                Text(file.patches.joined(separator: " + "))
                    .font(Theme.detail)
                    .foregroundStyle(.secondary)
                    .lineLimit(1)
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            // A file a patch adds or takes out says so.
            if file.change != .patched {
                Text(file.change.word)
                    .font(Theme.detail)
                    .foregroundStyle(file.change == .removed ? Theme.bad : Theme.good)
                    .fixedSize()
            }
        }
        .padding(.horizontal, 10)
        .padding(.vertical, 4)
    }
}
